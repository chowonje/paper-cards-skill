from __future__ import annotations

import hashlib
import json
import shlex
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_modes import prepare_paper as prepare, qa_check as qa

DATA = b"%PDF-1.7\nsynthetic test identity\n"
DIGEST = hashlib.sha256(DATA).hexdigest()
META = f"""---
title: "Paper"
authors: [Example]
year: 2020
source: "arXiv:2005.11401v4"
tags: [paper-card]
card_version: 2
mode: study
language: ko
pdf_sha256: {DIGEST}
---
# Paper
"""
STUDY = (
    META
    + """
## 30초 요약
방법을 설명한다. [C1]
## 이 논문이 풀려는 문제
질문에 맞는 자료를 찾는다.
## 핵심 아이디어 3개
- 문서를 찾는다. [C1]
- 답을 만든다. [C1]
- 성능을 비교한다. [C2]
## 그림으로 이해하기
표의 두 열을 비교한다. [C2]
## 꼭 기억할 수식
핵심 수식 없음.
## 예시로 이해하기
가상 예시로 도서관에서 책을 찾는다.
## 이 논문이 증명하지 못한 것
다른 시험셋으로 일반화할 수 없다.
## 이 논문을 읽고 나면 알게 되는 것
자료 선택을 설명할 수 있다.
## 다음에 읽으면 좋은 것
검색 방법을 살펴본다.
## 핵심 주장별 근거
| ID | 핵심 주장 | 적용 조건 | 원문 위치 | 대조할 값 |
|---|---|---|---|---|
| C1 | 문서를 찾는다 | 논문의 검색기 | pdf p.1 §1 | — |
| C2 | 점수는 56.8이다 | 표준 시험셋 | pdf p.2 Table 1 | 56.8 |
"""
)


class RegressionTests(unittest.TestCase):
    def test_empty_study_even_without_v2_metadata(self):
        text = META.split("card_version")[0] + "---\n" + "\n".join(qa.KOREAN_STUDY_HEADINGS)
        self.assertTrue(qa.check_card_text(text, None).hard)

    def test_empty_full_even_with_marker_words(self):
        text = META.split("card_version")[0] + "---\n" + "\n".join(qa.KOREAN_APPENDIX_HEADINGS)
        text += "\n원문 페이지\n### Figure/Table Coverage Ledger\n"
        self.assertTrue(qa.check_card_text(text, None).hard)

    def test_physical_page_ranges(self):
        with patch.object(qa, "pdf_pages", return_value=19):
            for ref in ("p.0", "p.20 (printed p.333)", "p.2-9999", "p.3–2", "p.2–p.20"):
                with self.subTest(ref=ref):
                    self.assertTrue(qa.check_pdf_backed_rules(ref, Path(__file__), require_inventory=False).hard)
            self.assertFalse(
                qa.check_pdf_backed_rules(
                    "pdf p.2-19 (printed p.21-38)", Path(__file__), require_inventory=False
                ).hard
            )

    def test_pdfinfo_blank_title_does_not_capture_subject(self):
        info = "Title:  \nSubject:  \nCreationDate: 2024\nPages: 19\n"
        with (
            patch.object(prepare, "run_command", return_value=unittest.mock.Mock(stdout=info, returncode=0)),
            patch.object(prepare, "first_page_text", return_value="arXiv:2005.11401v4 [cs.CL] 12 Apr 2021"),
        ):
            metadata = prepare.pdfinfo_metadata(Path("rag.pdf"), "pdfinfo", "pdftotext")
        self.assertEqual((metadata.title, metadata.year), ("rag", 2020))


class V2Tests(unittest.TestCase):
    def test_valid_study_without_pdf_requires_review(self):
        result = qa.check_card_text(STUDY, None)
        self.assertEqual(result.hard, ())
        self.assertTrue(result.warn)

    def test_incomplete_or_unlinked_content(self):
        for old, new in [
            ("## 30초 요약", "## 30초 요약 추가"),
            ("## 30초 요약", "<!-- ## 30초 요약 -->"),
            ("## 30초 요약", "```\n## 30초 요약\n```"),
            ("## 30초 요약", "## 30초 요약\n현황\n## 30초 요약"),
            ("방법을 설명한다. [C1]", "[C1]"),
            ("방법을 설명한다. [C1]", "방법을 설명한다."),
            ("- 답을 만든다. [C1]", ""),
            ("- 답을 만든다. [C1]", "- 답을 만든다."),
            ("- 답을 만든다. [C1]", "- 답을 만든다. [C8]"),
            ("가상 예시로 도서관에서 책을 찾는다.", "<!-- 내용 -->"),
            ("질문에 맞는 자료를 찾는다.", "> [!note] 해석\n> [C1]"),
            ("authors: [Example]", "authors: []"),
            ("year: 2020", "year: 0"),
            ("mode: study", "mode: full"),
            ("language: ko", "language: en"),
            ("card_version: 2", "card_version: 3"),
            (DIGEST, "invalid"),
            ("| C2 |", "| C1 |"),
            ("| 표준 시험셋 |", "|  |"),
            ("| 표준 시험셋 |", "| - |"),
            ("pdf p.1 §1", "printed p.1 §1"),
            ("pdf p.1 §1", "pdf p.1"),
            ("pdf p.1 §1", "pdf p.0 §1"),
            ("56.8이다", "56.9이다"),
            ("| 56.8 |", "| — |"),
            ("| 56.8 |", "| 56.8x |"),
        ]:
            with self.subTest(old=old, new=new):
                self.assertIn(old, STUDY)
                self.assertTrue(qa.check_card_text(STUDY.replace(old, new), None).hard)

    def test_source_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "paper.pdf"
            pdf.write_bytes(DATA)
            with (
                patch.object(qa, "pdf_pages", return_value=2),
                patch.object(
                    qa,
                    "pdf_text_pages",
                    return_value=["arXiv:2005.11401v4\n1 Methods", "Table 1: scores 56.8/68.0"],
                ),
            ):
                self.assertEqual(qa.check_card_text(STUDY, pdf), qa.CheckResult((), ()))
                for old, new in [
                    ("p.2 Table 1", "p.1 Table 1"),
                    ("Table 1", "Table 2"),
                    ("56.8", "56.9"),
                    ("56.8", "6.8"),
                    ("56.8", "56"),
                    ("11401v4", "11401v2"),
                    ("11401v4", "11401v42"),
                    ("§1", "Abstract"),
                    (DIGEST, "0" * 64),
                ]:
                    with self.subTest(old=old, new=new):
                        self.assertTrue(qa.check_card_text(STUDY.replace(old, new), pdf).hard)


class IntegrationTests(unittest.TestCase):
    def test_strict_requires_source_and_rejects_legacy(self):
        self.assertTrue(qa.check_card_text(STUDY, None, strict=True).hard)
        legacy = STUDY.replace("card_version: 2\n", "").replace(f"pdf_sha256: {DIGEST}\n", "")
        self.assertTrue(any("V2" in msg for msg in qa.check_card_text(legacy, None, strict=True).hard))
        with (
            patch.object(qa, "pdf_pages", return_value=None),
            patch.object(qa, "pdf_text_pages", return_value=None),
        ):
            result = qa.check_card_text(STUDY, Path(__file__), strict=True)
            self.assertTrue(result.warn)
            self.assertTrue(any("--strict" in msg for msg in result.hard))

    def test_all_examples_and_reader_only_changes(self):
        folder = Path(__file__).resolve().parents[1] / "examples" / "cards"
        for card in folder.glob("*.md"):
            with self.subTest(card=card.name):
                self.assertEqual(qa.check_card(card, None).hard, ())
        for slug, original in (("attention", "28.4"), ("bert", "93.2"), ("rag", "57.9")):
            with self.subTest(slug=slug):
                text = (folder / f"{slug}-study-v2.md").read_text(encoding="utf-8")
                self.assertIn(original, text.split("## 핵심 주장별 근거")[0])
                self.assertTrue(qa.check_card_text(text.replace(original, "90.99", 1), None).hard)

    def test_arxiv_page_links(self):
        ref = "\n[C2]: https://arxiv.org/pdf/2005.11401v4#page=2"
        self.assertFalse(qa.check_card_text(STUDY + ref, None).hard)
        self.assertTrue(qa.check_card_text(STUDY + ref.replace("page=2", "page=1"), None).hard)

    def test_caption_and_section_locators(self):
        self.assertTrue(qa.has_locator("Table 2", "Table 2: Evaluation"))
        self.assertFalse(qa.has_locator("Table 2", "See Table 2 for details"))
        self.assertTrue(qa.has_locator("§3.1", "3.1   Method"))
        self.assertFalse(qa.has_locator("§3.1", "Our score was 3.1."))
        self.assertFalse(qa.has_locator("Appendix D", "Appendix B"))
        self.assertTrue(qa.has_locator("open Natural Questions", "open Natural\nQuestions"))

    def test_inline_math_measures_only_math(self):
        self.assertFalse(qa.check_readability_warnings("$x$ and the rest of the sentence before $y$."))
        self.assertTrue(qa.check_readability_warnings("$01234567890123456789$"))

    def test_six_template_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "paper's draft.pdf"
            pdf.write_bytes(DATA)
            for language in ("ko", "en"):
                for mode in ("study", "full", "evidence"):
                    with self.subTest(language=language, mode=mode):
                        args = prepare.parse_args(
                            [
                                "prepare",
                                str(pdf),
                                "--out",
                                tmp,
                                "--language",
                                language,
                                "--mode",
                                mode,
                                "--slug",
                                f"{language}-{mode}",
                            ]
                        )
                        metadata = prepare.PaperMetadata('A "quoted" {{year}} title', 2020, 1)
                        with (
                            patch.object(prepare, "pdfinfo_metadata", return_value=metadata),
                            patch.object(prepare, "require_tool", side_effect=str),
                            patch.object(prepare, "render_pages", return_value=1),
                            patch.object(prepare, "extract_text"),
                        ):
                            paths = prepare.prepare(args)
                            with self.assertRaises(prepare.UsageError):
                                prepare.prepare(args)
                        manifest = json.loads(paths.manifest_path.read_text())
                        self.assertEqual(manifest["pdf_sha256"], DIGEST)
                        self.assertEqual(manifest["review"]["status"], "pending")
                        self.assertEqual(manifest["output_mode"], mode)
                        self.assertEqual(manifest["output_language"], language)
                        prompt = paths.prompt_path.read_text()
                        command = next(line for line in prompt.splitlines() if "--strict" in line)
                        self.assertEqual(
                            shlex.split(command)[-4:], [str(paths.card_path), "--paper", str(pdf), "--strict"]
                        )
                        draft = paths.card_path.read_text()
                        self.assertIn(json.dumps(metadata.title), draft)
                        self.assertIn(f"pdf_sha256: {DIGEST}", draft)
                        self.assertTrue(qa.check_card_text(draft, None).hard)
                        filled = (
                            draft.replace("{{year}}", "retrieval")
                            .replace("authors: []", "authors: [Example]")
                            .replace("pdf p.N TODO | TODO", "pdf p.1 §1 | —")
                            .replace("pdf p.N", "pdf p.1")
                            .replace("Figure TODO", "Figure 1")
                            .replace("Table TODO", "Table 1")
                            .replace("TODO", "Example")
                        )
                        self.assertEqual(qa.check_card_text(filled, None).hard, ())
                        with (
                            patch.object(qa, "pdf_pages", return_value=1),
                            patch.object(
                                qa,
                                "pdf_text_pages",
                                return_value=["1 Overview\nFigure 1: Model\nTable 1: Results"],
                            ),
                        ):
                            self.assertEqual(qa.check_card_text(filled, pdf, strict=True), qa.CheckResult((), ()))
                        if mode != "study":
                            empty_ledger = filled.replace("### Figure/Table Coverage Ledger", "### Notes")
                            self.assertTrue(qa.check_card_text(empty_ledger, None).hard)
