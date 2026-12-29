#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///

# ─── How to run ───
# 1. Install uv (if not installed):
#      curl -LsSf https://astral.sh/uv/install.sh | sh
# 2. Run directly (no venv, no pip install needed):
#      uv run qa_check.py path/to/card.md [--paper path/to/paper.pdf]
# 3. Or make executable and run:
#      chmod +x qa_check.py && ./qa_check.py path/to/card.md [--paper path/to/paper.pdf]
# ──────────────────

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

PAGE_REF_PATTERN: Final = re.compile(
    r"(?P<printed>printed\s+|인쇄\s+)?\bp{1,2}\.\s*(\d{1,7})(?:\s*[-–—]\s*(?:p\.\s*)?(\d{1,7}))?", re.I
)
FRONTMATTER_PATTERN: Final = re.compile(r"\A---\n(.*?)\n---[ \t]*(?:\n|$)", re.DOTALL)
CLAIM_REF: Final = re.compile(r"\[(C\d+)\](?!:)")
ARXIV_ID: Final = re.compile(r"\barxiv:\s*(\d{4}\.\d{4,5}v\d+)\b", re.I)
NUMBER: Final = re.compile(r"(?<![\d.])[-+]?\d+(?:\.\d+)?(?!\d|\.\d)")
SUBSECTION_PATTERN: Final = re.compile(r"^## (\d+\.\d+[ .].*)$", re.MULTILINE)
TODO_PATTERN: Final = re.compile(r"\bTODO\b")
INLINE_MATH_PATTERN: Final = re.compile(r"(?<![\\$])\$(?!\$)([^$\n]+)(?<!\\)\$(?!\$)")
PDF_TOOL_TIMEOUT_SECONDS: Final = 120
KOREAN_APPENDIX_HEADINGS: Final[tuple[str, ...]] = (
    "## 한 문단 요약",
    "## 핵심 아이디어",
    "## 왜 중요한가",
    "# Evidence Appendix",
)
ENGLISH_APPENDIX_HEADINGS: Final[tuple[str, ...]] = (
    "## One-Paragraph Summary",
    "## Key Ideas",
    "## Why It Matters",
    "# Evidence Appendix",
)
FULL_SECTIONS: Final = {
    "ko": (
        "## 한 문단 요약",
        "## 핵심 아이디어",
        "## 수식으로 보는 핵심",
        "## 왜 중요한가",
        "## 기억할 수치",
        "## 그림·표 한눈에 보기",
        "## 한계와 조심할 점",
        "# Evidence Appendix",
        "## 문서 신원",
        "## 핵심 주장별 근거",
        "## 수식 근거",
        "## 그림·표 근거",
        "## QA 메모",
    ),
    "en": (
        "## One-Paragraph Summary",
        "## Key Ideas",
        "## Core Formula",
        "## Why It Matters",
        "## Memorable Numbers",
        "## Figure/Table At a Glance",
        "## Limitations And Cautions",
        "# Evidence Appendix",
        "## Document Identity",
        "## Evidence By Claim",
        "## Formula Evidence",
        "## Figure/Table Evidence",
        "## QA Notes",
    ),
}
TABLE_HEADERS: Final = {
    "ko": ("ID", "핵심 주장", "적용 조건", "원문 위치", "대조할 값"),
    "en": ("ID", "Claim", "Scope", "Source", "Values"),
}
KOREAN_STUDY_HEADINGS: Final[tuple[str, ...]] = (
    "## 30초 요약",
    "## 이 논문이 풀려는 문제",
    "## 핵심 아이디어 3개",
    "## 그림으로 이해하기",
    "## 꼭 기억할 수식",
    "## 예시로 이해하기",
    "## 이 논문을 읽고 나면 알게 되는 것",
    "## 다음에 읽으면 좋은 것",
)
ENGLISH_STUDY_HEADINGS: Final[tuple[str, ...]] = (
    "## 30-Second Summary",
    "## Problem This Paper Tries To Solve",
    "## Three Core Ideas",
    "## Understand It With Figures",
    "## Formula To Remember",
    "## Understand It By Example",
    "## What You Will Know After Reading",
    "## What To Read Next",
)
CardKind = Literal["study", "appendix", "legacy"]


@dataclass(frozen=True, slots=True)
class CheckResult:
    hard: tuple[str, ...]
    warn: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CliArgs:
    card_path: Path
    paper_path: Path | None
    strict: bool


@dataclass(frozen=True, slots=True)
class Claim:
    identifier: str
    page: int
    locator: str
    values: tuple[str, ...]
    scope: str


def parse_args(argv: list[str]) -> CliArgs:
    parser = argparse.ArgumentParser(description="Check a Markdown paper card.")
    parser.add_argument("card_path", type=Path)
    parser.add_argument("--paper", type=Path, dest="paper_path")
    parser.add_argument("--strict", action="store_true", help="require V2, PDF and zero warnings")
    return CliArgs(**vars(parser.parse_args(argv[1:])))


def run_text_command(command: list[str]) -> str | None:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            check=False,
            text=True,
            timeout=PDF_TOOL_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout


def pdf_pages(pdf_path: Path) -> int | None:
    pdfinfo = shutil.which("pdfinfo")
    if pdfinfo is None:
        return None
    output = run_text_command([pdfinfo, str(pdf_path)])
    if output is None:
        return None
    match = re.search(r"Pages:\s+(\d+)", output)
    if match is None:
        return None
    return int(match.group(1))


def pdf_text_pages(pdf_path: Path) -> list[str] | None:
    pdftotext = shutil.which("pdftotext")
    if pdftotext is None:
        return None
    output = run_text_command([pdftotext, "-layout", str(pdf_path), "-"])
    return output.removesuffix("\f").split("\f") if output else None


def meaningful(text: str) -> bool:
    text = re.sub(r"^(?:> *\[!\w+\]|#{3,} ).*$", "", text, flags=re.M)
    cleaned = CLAIM_REF.sub("", text).strip().strip("\"'")
    return bool(re.search(r"[^\W_]", cleaned)) and cleaned.lower() not in {"null", "none", "tbd", "n/a"}


def frontmatter(text: str, hard: list[str]) -> dict[str, str]:
    match = FRONTMATTER_PATTERN.match(text)
    if not match:
        hard.append("H1 frontmatter missing")
        return {}
    fields = {}
    for key, raw in re.findall(r"^([\w-]+):[ \t]*(.*)$", match[1], re.M):
        if key in fields:
            hard.append(f"H1 duplicate frontmatter field: {key}")
        fields[key] = raw.strip().strip("\"'")
    for key in ("title", "authors", "year", "source", "tags"):
        if key not in fields:
            hard.append(f"H1 frontmatter field missing: {key}")
    if "card_version" in fields or "pdf_sha256" in fields:
        if fields.get("card_version") != "2":
            hard.append("H1 missing or unsupported card_version")
        for key in ("title", "authors", "source", "tags"):
            if not meaningful(fields.get(key, "")):
                hard.append(f"H1 empty V2 metadata: {key}")
        if not re.fullmatch(r"[1-9]\d{3}", fields.get("year", "")):
            hard.append("H1 verify the four-digit publication year")
        if not re.fullmatch(r"[a-f0-9]{64}", fields.get("pdf_sha256", "")):
            hard.append("H1 invalid pdf_sha256")
        if fields.get("language") not in {"ko", "en"} or fields.get("mode") not in {"study", "full", "evidence"}:
            hard.append("H1 invalid V2 language or mode")
    return fields


def check_todos(text: str) -> tuple[str, ...]:
    if not TODO_PATTERN.search(text) and not re.search(
        r"{{(?:title|year|mode_code|language_code|pdf_sha256)}}|\bpdf p\.N\b", text
    ):
        return ()
    return ("H7 TODO placeholders remain",)


def check_sections(text: str) -> tuple[str, ...]:
    failures: list[str] = []
    if "# 논문 전체 요약" not in text:
        failures.append("H2 missing '# 논문 전체 요약'")
    for promoted in SUBSECTION_PATTERN.findall(text):
        failures.append(f"H3 subsection promoted to top-level card: ## {promoted[:40]}")
    sections = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
    for section in sections:
        name = section.splitlines()[0][:40]
        if name.startswith("그림·표 커버리지"):
            continue
        if "원문 페이지" not in section:
            failures.append(f"H4 source page missing: ## {name}")
    if "그림·표 커버리지" not in text:
        failures.append("H6 missing figure/table coverage ledger")
    return tuple(failures)


def prose_only(markdown: str) -> str:
    """Ignore comments and fenced examples when finding headings and claims."""
    lines = []
    fence = ""
    for line in re.sub(r"<!--.*?(?:-->|\Z)", "", markdown, flags=re.S).splitlines():
        if fence:
            if line.strip().startswith(fence):
                fence = ""
        elif match := re.match(r"^ {0,3}(\x60{3,}|~{3,})", line):
            fence = match[1]
        else:
            lines.append(line.rstrip())
    return "\n".join(lines)


def split_sections(text: str, hard: list[str]) -> dict[str, str]:
    sections = {}
    chunks = re.split(r"^(#{1,2} [^\n]+)$", text, flags=re.M)
    for heading, body in zip(chunks[1::2], chunks[2::2]):
        if heading in sections:
            hard.append(f"H2 duplicate heading: {heading}")
        sections[heading] = body.strip()
    return sections


def rows(section: str) -> list[tuple[str, ...]]:
    return [
        tuple(cell.strip() for cell in line[1:-1].split("|"))
        for line in section.splitlines()
        if line.startswith("|") and line.endswith("|")
    ]


def result_numbers(text: str) -> set[str]:
    # Sections, versions and page markers are not experimental results.
    text = re.sub(r"(?:§|[vV]|\bp\.)\s*\d+(?:\.\d+)*|\d+(?:\.\d+)+절", "", text)
    return {m[0] for m in NUMBER.finditer(text) if "." in m[0] or text[m.end() :].lstrip().startswith("%")}


def check_cited_numbers(reader: str, claims: list[Claim], hard: list[str]) -> None:
    # Compare paragraph-level citations. Exclude worked examples and mathematical derivations.
    known = {c.identifier: set(c.values) | result_numbers(c.scope) for c in claims}
    skip = {
        "## 꼭 기억할 수식",
        "## Formula To Remember",
        "## 예시로 이해하기",
        "## Understand It By Example",
        "## Core Formula",
        "## 수식으로 보는 핵심",
    }
    for heading, body in split_sections(reader, []).items():
        if not heading.startswith("## ") or heading in skip:
            continue
        for paragraph in re.split(r"\n\s*\n|\n(?=[|*+-] )", body):
            cited = CLAIM_REF.findall(paragraph)
            missing = result_numbers(paragraph)
            for identifier in cited:
                missing -= known.get(identifier, set())
            if missing:
                hard.append(f"H8 {heading} results missing from cited rows: {sorted(missing)}")


def claim_table(section: str, language: str, reader: str, hard: list[str]) -> list[Claim]:
    table = rows(section)
    if (
        len(table) < 3
        or table[0] != TABLE_HEADERS[language]
        or len(table[1]) != 5
        or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in table[1])
    ):
        hard.append("H8 missing or malformed five-column claim table")
        return []
    claims = []
    ids: set[str] = set()
    for n, row in enumerate(table[2:], start=1):
        if len(row) != 5:
            hard.append(f"H8 expected five cells in claim row {n}")
            continue
        identifier, claim, scope, source, raw = row
        if not re.fullmatch(r"C[1-9]\d*", identifier) or identifier in ids:
            hard.append(f"H8 invalid or duplicate claim ID in row {n}")
            continue
        ids.add(identifier)
        if not meaningful(claim) or not meaningful(scope):
            hard.append(f"H8 {identifier} missing claim or comparison scope")
        ref = re.fullmatch(r"pdf p\.([1-9]\d{0,6})\s+(.+)", source)
        if not ref or not meaningful(ref[2]) or PAGE_REF_PATTERN.search(ref[2]):
            hard.append(f"H8 {identifier} expected one physical page and locator")
            continue
        values = () if raw == "—" else tuple(item.strip() for item in raw.split(","))
        numbers = set(NUMBER.findall(claim))
        if any(not NUMBER.fullmatch(v) or v not in numbers for v in values):
            hard.append(f"H8 {identifier} values must be numbers in the claim")
        # Do not silently drop decimal results or percentages from the PDF check.
        results = result_numbers(claim)
        if results.difference(values):
            hard.append(f"H8 {identifier} missing result in Values: {sorted(results.difference(values))}")
        claims.append(Claim(identifier, int(ref[1]), ref[2], values, scope))
    cited = set(CLAIM_REF.findall(reader))
    if ids != cited:
        hard.append(f"H8 unresolved references {sorted(cited - ids)}, unused claims {sorted(ids - cited)}")
    check_cited_numbers(reader, claims, hard)
    return claims


def ledger_rows(section: str) -> list[tuple[str, ...]]:
    chunks = re.split(r"^### Figure/Table Coverage Ledger$", section, maxsplit=1, flags=re.M)
    if len(chunks) < 2:
        return []
    return rows(re.split(r"^#{1,3} ", chunks[1], maxsplit=1, flags=re.M)[0])[2:]


def check_ledger(section: str, hard: list[str]) -> None:
    data = ledger_rows(section)
    if not data:
        hard.append("H6 missing figure/table coverage ledger or rows")
    for n, row in enumerate(data, start=1):
        if len(row) != 4 or not all(meaningful(c) for c in row) or not re.match(r"pdf p\.[1-9]\d*\b", row[1]):
            hard.append(f"H6 invalid ledger row {n}: include a physical PDF page and status")


def check_readability_warnings(text: str) -> tuple[str, ...]:
    warnings: list[str] = []
    if any(len(span) >= 20 for span in INLINE_MATH_PATTERN.findall(text)):
        warnings.append("W3 card contains long inline LaTeX; prefer block math or equation image")
    for line_number, line in enumerate(text.splitlines(), start=1):
        has_visual_term = re.search(r"(?:Figure|Fig\.|Table|그림|표)", line) is not None
        if has_visual_term and len(line) > 280:
            warnings.append(f"W4 long figure/table line in card: line {line_number}")
    return tuple(warnings)


def check_content(text: str, meta: dict[str, str], hard: list[str]) -> tuple[CardKind, list[Claim]]:
    sections = split_sections(text, hard)
    study = {"ko": KOREAN_STUDY_HEADINGS, "en": ENGLISH_STUDY_HEADINGS}
    appendix = {"ko": KOREAN_APPENDIX_HEADINGS, "en": ENGLISH_APPENDIX_HEADINGS}
    is_full = "# Evidence Appendix" in sections
    v2 = meta.get("card_version") == "2"
    if not v2 and not is_full and not any(h in sections for hs in study.values() for h in hs):
        hard.extend(check_sections(text))
        return "legacy", []

    choices = appendix if is_full else study
    language = max(choices, key=lambda lang: len(sections.keys() & set(choices[lang])))
    required = choices[language]
    if v2:
        expects_full = meta.get("mode") in {"full", "evidence"}
        if expects_full != is_full or meta.get("language") != language:
            hard.append("H2 card headings disagree with V2 language or mode")
        if is_full:
            required = FULL_SECTIONS[language]
        else:
            limits = "## 이 논문이 증명하지 못한 것" if language == "ko" else "## What This Paper Does Not Prove"
            required = (*required[:6], limits, *required[6:], FULL_SECTIONS[language][9])
        if tuple(h for h in sections if h in required) != required:
            hard.append("H2 missing or out-of-order V2 headings")
        if not text.lstrip().startswith("# ") or not meaningful(text.lstrip().splitlines()[0][2:]):
            hard.append("H2 missing paper title")

    for heading in required:
        if heading not in sections:
            hard.append(f"H2 missing heading: {heading}")
        elif heading.startswith("## ") and not meaningful(sections[heading]):
            hard.append(f"H2 empty section: {heading}")

    boundary = "# Evidence Appendix" if is_full else FULL_SECTIONS[language][9]
    parts = re.split(rf"^{re.escape(boundary)}$", text, maxsplit=1, flags=re.M)
    reader, appendix_body = parts[0], parts[-1]
    if is_full:
        if v2:
            if "Reader Card" not in reader:
                hard.append("H2 missing Reader Card marker")
            check_ledger(sections.get(required[11], ""), hard)
        else:
            if not re.search(r"(?:원문 페이지|Source pages).*?p\.\d+", appendix_body):
                hard.append("H4 missing source page references in appendix")
            if "Figure/Table Coverage Ledger" not in appendix_body:
                hard.append("H6 missing figure/table coverage ledger")
    ideas = sections.get(required[1 if is_full else 2], "")
    bullets = re.findall(r"^(?:[-+*]|\d+[.)])[ \t]+(.+)$", ideas, re.M)
    if not is_full or v2:
        if len(bullets) != 3 or not all(meaningful(item) for item in bullets):
            hard.append("H2 expected three nonempty core idea bullets")
    claims = []
    if v2:
        summary = sections.get(required[0], "")
        if not all(CLAIM_REF.search(item) for item in [summary, *bullets]):
            hard.append("H8 cite the summary and each core idea with [C1]-style references")
        evidence_heading = FULL_SECTIONS[language][9]
        claims = claim_table(sections.get(evidence_heading, ""), language, reader, hard)
        if version := ARXIV_ID.search(meta.get("source", "")):
            urls = {claim.identifier: f"https://arxiv.org/pdf/{version[1]}#page={claim.page}" for claim in claims}
            for identifier, url in re.findall(r"^\[(C\d+)\]:\s*(https://arxiv.org/pdf/\S+)", text, re.M):
                if urls.get(identifier) != url:
                    hard.append(
                        f"H8 {identifier} arXiv link disagrees with the edition or page in the claim table"
                    )
    return ("appendix" if is_full else "study"), claims


def has_locator(locator: str, page: str) -> bool:
    """Match a caption, section heading, or literal text fragment on the cited page."""
    if visual := re.fullmatch(r"(Table|Figure|Fig\.|그림|표)\s*(\d+)", locator, re.I):
        label = r"(?:Table|표)" if visual[1].lower() in {"table", "표"} else r"(?:Figure|Fig\.|그림)"
        return bool(re.search(rf"(?:^|[ \t]{{2,}}){label}\s*{visual[2]}(?!\d)(?:[:.]|\s+)", page, re.I | re.M))
    if heading := re.fullmatch(r"§\s*(\d+(?:\.\d+)*)|Appendix ([A-Z])", locator):
        prefix = re.escape(heading[1]) if heading[1] else rf"(?:Appendix\s+)?{heading[2]}"
        return bool(re.search(rf"(?:^|[ \t]{{2,}}){prefix}\.?[ \t]+[^\W\d_]", page, re.M))
    # Continued sections can cite a short distinctive phrase on that page.
    return " ".join(locator.casefold().split()) in " ".join(page.casefold().split())


def check_source_claims(claims: list[Claim], pages: list[str], meta: dict[str, str], hard: list[str]) -> None:
    identifier = ARXIV_ID.search(pages[0])
    if identifier and identifier[1].lower() not in {
        ref.lower() for ref in ARXIV_ID.findall(meta.get("source", ""))
    }:
        hard.append(f"H9 confirm source version arXiv:{identifier[1]} from page 1")
    for claim in claims:
        if claim.page > len(pages) or not pages[claim.page - 1].strip():
            hard.append(f"H9 {claim.identifier} no readable text for p.{claim.page}")
            continue
        page = pages[claim.page - 1].replace("−", "-")
        if not has_locator(claim.locator, page):
            hard.append(f"H9 {claim.identifier} {claim.locator} absent on p.{claim.page}")
        missing = set(claim.values) - set(NUMBER.findall(page))
        if missing:
            hard.append(f"H9 {claim.identifier} values absent on p.{claim.page}: {sorted(missing)}")


def check_pdf_backed_rules(
    text: str,
    paper_path: Path | None,
    *,
    require_inventory: bool,
    meta: dict[str, str] | None = None,
    claims: list[Claim] | None = None,
) -> CheckResult:
    hard: list[str] = []
    warn: list[str] = []
    if paper_path is None:
        warn.append("W0 PDF-backed checks skipped; no --paper supplied")
    elif not paper_path.is_file():
        return CheckResult(hard=(f"H0 paper file missing: {paper_path}",), warn=())
    page_count = pdf_pages(paper_path) if paper_path else None
    if paper_path and not page_count:
        warn.append("W0 pdfinfo unavailable or could not read page count")
    for ref in PAGE_REF_PATTERN.finditer(text):
        if ref["printed"]:
            continue
        first, last = int(ref[2]), int(ref[3] or ref[2])
        if not 1 <= first <= last or (page_count is not None and last > page_count):
            hard.append(f"H5 invalid physical page range: {ref[0]}")

    v2 = meta is not None and meta.get("card_version") == "2"
    if paper_path and v2:
        with paper_path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != meta.get("pdf_sha256"):
            hard.append("H9 PDF digest differs from prepared source")

    if paper_path and (require_inventory or v2):
        pages = pdf_text_pages(paper_path)
        if not pages or not any(page.strip() for page in pages):
            warn.append("W0 PDF text unavailable; verify claims and figures manually")
        else:
            if page_count and len(pages) != page_count:
                warn.append("W0 extracted text page count differs from PDF")
            if v2:
                check_source_claims(claims or [], pages, meta, hard)
                for row in ledger_rows(text):
                    if len(row) != 4 or not re.fullmatch(r"(Table|Figure|Fig\.|그림|표)\s*\d+", row[0], re.I):
                        continue
                    if ref := re.fullmatch(r"pdf p\.([1-9]\d{0,6})", row[1]):
                        n = int(ref[1])
                        if n > len(pages) or not has_locator(row[0], pages[n - 1]):
                            hard.append(f"H6 {row[0]} missing on the ledger page p.{n}")
            if require_inventory:
                # Inventory from captions, preserving gaps in the numbering.
                inventory_text = "\n".join(pages)
                coverage = "\n".join(row[0] for row in ledger_rows(text)) if v2 else text
                for label, aliases in (("Figure", r"그림|Figure|Fig\."), ("Table", "표|Table")):
                    ids = set(re.findall(rf"\b{label}\s+(\d+)\s*[:.](?!\d)", inventory_text))
                    missing = sorted(n for n in ids if not re.search(rf"(?:{aliases})\s*{n}\b", coverage))
                    if missing:
                        warn.append(f"W1 missing {label} coverage: {missing}")
    return CheckResult(hard=tuple(hard), warn=tuple(warn))


def check_card_text(text: str, paper_path: Path | None, *, strict: bool = False) -> CheckResult:
    hard: list[str] = []
    meta = frontmatter(text, hard)
    if strict and meta.get("card_version") != "2":
        hard.append("H1 --strict requires a V2 card")
    hard.extend(check_todos(text))
    body = prose_only(FRONTMATTER_PATTERN.sub("", text))
    kind, claims = check_content(body, meta, hard)
    result = check_pdf_backed_rules(body, paper_path, require_inventory=kind != "study", meta=meta, claims=claims)
    warnings = list(result.warn)
    if kind != "legacy":
        warnings.extend(check_readability_warnings(body))
    hard.extend(result.hard)
    if strict and warnings:
        hard.append("H0 --strict requires PDF-backed checks and no warnings")
    return CheckResult(tuple(hard), tuple(warnings))


def check_card(card_path: Path, paper_path: Path | None, *, strict: bool = False) -> CheckResult:
    try:
        return check_card_text(card_path.read_text(encoding="utf-8"), paper_path, strict=strict)
    except (OSError, UnicodeError) as error:
        return CheckResult(hard=(f"H0 could not read card or PDF: {error}",), warn=())


def main() -> int:
    args = parse_args(sys.argv)
    result = check_card(args.card_path, args.paper_path, strict=args.strict)
    for finding in result.hard:
        print(f"FAIL  {finding}")
    for finding in result.warn:
        print(f"WARN  {finding}")
    if result.hard:
        return 1
    if result.warn:
        print("PASS  warning review required")
    else:
        print("PASS  mechanical checks only. Review source interpretation separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
