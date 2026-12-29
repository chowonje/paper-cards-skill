#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///

# ─── How to run ───
# 1. Install uv (if not installed):
#      curl -LsSf https://astral.sh/uv/install.sh | sh
# 2. Run directly (no venv, no pip install needed):
#      uv run prepare_paper.py path/to/paper.pdf [--out paper-card-runs]
# 3. Or make executable and run:
#      chmod +x prepare_paper.py && ./prepare_paper.py path/to/paper.pdf [--out paper-card-runs]
# ──────────────────

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final, Literal, Sequence, assert_never

DEFAULT_OUT_DIR: Final = Path("paper-card-runs")
DEFAULT_DPI: Final = 110
DEFAULT_MAX_PAGES: Final = 50
LANGUAGE_ENV_VAR: Final = "PAPER_CARD_LANGUAGE"
MODE_ENV_VAR: Final = "PAPER_CARD_MODE"
PDF_TOOL_TIMEOUT_SECONDS: Final = 120
SKILL_DIR: Final = Path(__file__).resolve().parents[1]
USAGE: Final = (
    "usage: prepare_paper.py <paper.pdf> [--out DIR] [--dpi N] "
    "[--max-pages N] [--slug NAME] [--language ko|en] [--mode study|evidence|full]"
)
SLUG_PATTERN: Final = re.compile(r"[^a-z0-9]+")
YEAR_PATTERN: Final = re.compile(r"\b(?:19|20)\d{2}\b")
PAGES_PATTERN: Final = re.compile(r"Pages:\s+(\d+)")
TITLE_PATTERN: Final = re.compile(r"^Title:[ \t]*(.*)$", re.MULTILINE)
ARXIV_YEAR: Final = re.compile(r"\barXiv:\s*(\d{2})\d{2}\.\d{4,5}", re.I)
Language = Literal["ko", "en"]
OutputMode = Literal["study", "evidence", "full"]


@dataclass(frozen=True, slots=True)
class CliArgs:
    pdf_path: Path
    out_dir: Path
    dpi: int
    max_pages: int
    slug: str | None
    language: Language
    mode: OutputMode


@dataclass(frozen=True, slots=True)
class PreparedPaths:
    run_dir: Path
    pages_dir: Path
    text_dir: Path
    cards_dir: Path
    equations_dir: Path
    card_path: Path
    prompt_path: Path
    manifest_path: Path


@dataclass(frozen=True, slots=True)
class PaperMetadata:
    title: str
    year: int
    page_count: int | None


class UsageError(Exception):
    pass


def parse_positive_int(raw: str, label: str) -> int:
    try:
        value = int(raw)
    except ValueError as error:
        raise UsageError(f"{label} must be an integer: {raw}") from error
    if value < 1:
        raise UsageError(f"{label} must be >= 1: {raw}")
    return value


def normalize_user_slug(raw: str) -> str:
    value = raw.strip()
    if not value:
        raise UsageError("--slug must not be empty")
    if "/" in value or "\\" in value or value in {".", ".."}:
        raise UsageError("--slug must be a file name, not a path")
    return slugify(value)


def parse_language(raw: str) -> Language:
    match raw.strip().lower():
        case "ko" | "korean":
            return "ko"
        case "en" | "english":
            return "en"
        case unsupported:
            raise UsageError(f"language must be ko or en: {unsupported}")


def parse_mode(raw: str) -> OutputMode:
    match raw.strip().lower():
        case "study":
            return "study"
        case "evidence":
            return "evidence"
        case "full":
            return "full"
        case unsupported:
            raise UsageError(f"mode must be study, evidence, or full: {unsupported}")


def default_language() -> Language:
    raw = os.environ.get(LANGUAGE_ENV_VAR)
    if raw is None or not raw.strip():
        return "ko"
    return parse_language(raw)


def default_mode() -> OutputMode:
    raw = os.environ.get(MODE_ENV_VAR)
    if raw is None or not raw.strip():
        return "study"
    return parse_mode(raw)


def parse_args(argv: list[str]) -> CliArgs:
    if len(argv) < 2:
        raise UsageError(USAGE)

    pdf_path = Path(argv[1])
    out_dir = DEFAULT_OUT_DIR
    dpi = DEFAULT_DPI
    max_pages = DEFAULT_MAX_PAGES
    slug: str | None = None
    language: Language = default_language()
    mode: OutputMode = default_mode()
    index = 2

    while index < len(argv):
        option_name = argv[index]
        if index + 1 >= len(argv):
            raise UsageError(f"missing argument for {option_name}")
        option_arg = argv[index + 1]
        match option_name:
            case "--out":
                out_dir = Path(option_arg)
            case "--dpi":
                dpi = parse_positive_int(option_arg, "--dpi")
            case "--max-pages":
                max_pages = parse_positive_int(option_arg, "--max-pages")
            case "--slug":
                slug = normalize_user_slug(option_arg)
            case "--language":
                language = parse_language(option_arg)
            case "--mode":
                mode = parse_mode(option_arg)
            case unexpected:
                raise UsageError(f"unknown option: {unexpected}")
        index += 2

    return CliArgs(
        pdf_path=pdf_path,
        out_dir=out_dir,
        dpi=dpi,
        max_pages=max_pages,
        slug=slug,
        language=language,
        mode=mode,
    )


def require_tool(name: str) -> str:
    tool = shutil.which(name)
    if tool is None:
        raise UsageError(f"required tool not found on PATH: {name}")
    return tool


def run_command(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            capture_output=True,
            check=False,
            text=True,
            timeout=PDF_TOOL_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise UsageError(f"command timed out after {PDF_TOOL_TIMEOUT_SECONDS}s: {command[0]}") from error


def read_pdf_header(pdf_path: Path) -> None:
    if not pdf_path.exists():
        raise UsageError(f"PDF not found: {pdf_path}")
    with pdf_path.open("rb") as handle:
        header = handle.read(5)
    if header != b"%PDF-":
        raise UsageError(f"input does not look like a PDF: {pdf_path}")


def slugify(value: str) -> str:
    slug = SLUG_PATTERN.sub("-", value.lower()).strip("-")
    if slug:
        return slug[:80].strip("-")
    return "paper-card"


def first_page_text(pdf_path: Path, pdftotext: str) -> str:
    completed = run_command([pdftotext, "-f", "1", "-l", "1", "-layout", str(pdf_path), "-"])
    if completed.returncode != 0:
        return ""
    return completed.stdout


def pdfinfo_metadata(pdf_path: Path, pdfinfo: str, pdftotext: str) -> PaperMetadata:
    completed = run_command([pdfinfo, str(pdf_path)])
    if completed.returncode != 0:
        return PaperMetadata(title=pdf_path.stem, year=0, page_count=None)
    title_match = TITLE_PATTERN.search(completed.stdout)
    pages_match = PAGES_PATTERN.search(completed.stdout)
    title = (title_match.group(1).strip() if title_match else "") or pdf_path.stem
    first_page = first_page_text(pdf_path, pdftotext)
    # A revision or PDF creation date can be years after the first submission.
    arxiv = ARXIV_YEAR.search(first_page)
    year_hint = YEAR_PATTERN.search(first_page)
    year = int(year_hint[0]) if year_hint else 0
    if arxiv:
        year = 2000 + int(arxiv[1])
    pages = int(pages_match.group(1)) if pages_match is not None else None
    return PaperMetadata(title=title, year=year, page_count=pages)


def make_paths(out_dir: Path, slug: str) -> PreparedPaths:
    if slug != slugify(slug):
        raise UsageError(f"unsafe slug: {slug}")
    run_dir = out_dir / slug
    return PreparedPaths(
        run_dir=run_dir,
        pages_dir=run_dir / "pages",
        text_dir=run_dir / "text",
        cards_dir=run_dir / "cards",
        equations_dir=run_dir / "assets" / "equations",
        card_path=run_dir / "cards" / f"{slug}.md",
        prompt_path=run_dir / "agent_prompt.md",
        manifest_path=run_dir / "run_manifest.json",
    )


def render_pages(args: CliArgs, paths: PreparedPaths, pdftoppm: str, page_count: int | None) -> int:
    render_count = min(page_count, args.max_pages) if page_count is not None else args.max_pages
    command = [
        pdftoppm,
        "-png",
        "-r",
        str(args.dpi),
        "-f",
        "1",
        "-l",
        str(render_count),
        str(args.pdf_path),
        str(paths.pages_dir / "page"),
    ]
    completed = run_command(command)
    if completed.returncode != 0:
        raise UsageError(completed.stderr.strip() or "pdftoppm failed")
    return render_count


def extract_text(pdf_path: Path, paths: PreparedPaths, pdftotext: str) -> None:
    text_path = paths.text_dir / "paper.txt"
    first_page_path = paths.text_dir / "page-1.txt"
    full_text = run_command([pdftotext, "-layout", str(pdf_path), str(text_path)])
    if full_text.returncode != 0:
        raise UsageError(full_text.stderr.strip() or "pdftotext failed")
    first_page = first_page_text(pdf_path, pdftotext)
    if not first_page:
        raise UsageError("pdftotext first page extraction failed")
    first_page_path.write_text(first_page, encoding="utf-8")


def render_template(template_name: str, values: Mapping[str, str]) -> str:
    text = (SKILL_DIR / "templates" / template_name).read_text(encoding="utf-8")
    return re.sub(r"{{(\w+)}}", lambda match: values[match[1]], text).rstrip() + "\n"


def full_scaffold_template_name(language: Language) -> str:
    match language:
        case "ko":
            return "card_scaffold.md"
        case "en":
            return "card_scaffold_en.md"
        case unreachable:
            assert_never(unreachable)


def study_scaffold_template_name(language: Language) -> str:
    match language:
        case "ko":
            return "card_scaffold_study.md"
        case "en":
            return "card_scaffold_study_en.md"
        case unreachable:
            assert_never(unreachable)


def scaffold_template_name(language: Language, mode: OutputMode) -> str:
    match mode:
        case "study":
            return study_scaffold_template_name(language)
        case "evidence" | "full":
            return full_scaffold_template_name(language)
        case unreachable:
            assert_never(unreachable)


def language_label(language: Language) -> str:
    match language:
        case "ko":
            return "Korean"
        case "en":
            return "English"
        case unreachable:
            assert_never(unreachable)


def language_instruction(language: Language) -> str:
    match language:
        case "ko":
            return (
                "Write the final card in Korean. Keep the mode-required headings "
                "in the Korean contract unless the template says otherwise."
            )
        case "en":
            return (
                "Write the final card in English. Keep mode-required headings and "
                "review notes in English unless the paper's original terminology is clearer."
            )
        case unreachable:
            assert_never(unreachable)


def mode_instruction(mode: OutputMode) -> str:
    match mode:
        case "study":
            return (
                "Generate a learner-facing study card. Use the study-mode section contract, "
                "keep the explanation readable for a first-time learner, and do not add an "
                "Evidence Appendix unless the caller regenerates with --mode full or --mode evidence."
            )
        case "evidence":
            return (
                "Generate the evidence/audit card: readable reader sections plus Evidence Appendix, "
                "Figure/Table Coverage Ledger, source-page evidence, formulas, and QA notes."
            )
        case "full":
            return (
                "Generate the full card: readable reader sections plus Evidence Appendix, "
                "Figure/Table Coverage Ledger, source-page evidence, formulas, and QA notes."
            )
        case unreachable:
            assert_never(unreachable)


def mode_final_checks(mode: OutputMode, language: Language) -> str:
    match mode:
        case "study":
            return "\n".join(
                [
                    "4. Keep the card learner-facing: short explanations, concrete examples, and no audit ledger.",
                    "5. Use the study-mode headings from `card_spec.md` exactly.",
                    "6. Explain figures and formulas only as much as needed for understanding.",
                    "7. Run:",
                ],
            )
        case "evidence" | "full":
            return "\n".join(
                [
                    "4. Keep the top card readable: short paragraphs, compact bullets, and no long inline LaTeX inside prose.",
                    "5. Put detailed figure/table coverage, table values, formula LaTeX, visual-reading uncertainty, and QA notes in `# Evidence Appendix`.",
                    "6. For formulas that are hard to read inline, use block math in Markdown or create a small SVG under the equation assets directory and link it from the card.",
                    f"7. {interpretation_callout_instruction(language)}",
                    "8. Run:",
                ],
            )
        case unreachable:
            assert_never(unreachable)


def interpretation_callout_instruction(language: Language) -> str:
    match language:
        case "ko":
            return "Keep interpretation inside `> [!note] 해석` callouts in `# Evidence Appendix`."
        case "en":
            return (
                "Keep interpretation inside `> [!note] Interpretation` callouts "
                "in `# Evidence Appendix`."
            )
        case unreachable:
            assert_never(unreachable)


def scaffold_values(metadata: PaperMetadata, paths: PreparedPaths, args: CliArgs, digest: str) -> Mapping[str, str]:
    return {
        "title": metadata.title, "year": str(metadata.year),
        "title_yaml": json.dumps(metadata.title, ensure_ascii=False),
        "mode_code": args.mode, "language_code": args.language, "pdf_sha256": digest,
        "card_relpath": paths.card_path.relative_to(paths.run_dir).as_posix(),
        "equations_dir_relpath": paths.equations_dir.relative_to(paths.run_dir).as_posix(),
    }


def agent_prompt(args: CliArgs, paths: PreparedPaths, metadata: PaperMetadata, rendered_pages: int) -> str:
    return render_template(
        "agent_prompt.md",
        {
            "pdf_path": str(args.pdf_path),
            "qa_command": shlex.join([
                "uv", "run", str(SKILL_DIR / "scripts" / "qa_check.py"), str(paths.card_path.absolute()),
                "--paper", str(args.pdf_path.absolute()), "--strict",
            ]),
            "skill_path": str(SKILL_DIR / "SKILL.md"),
            "card_spec_path": str(SKILL_DIR / "prompts" / "card_spec.md"),
            "generation_cautions_path": str(SKILL_DIR / "prompts" / "generation_cautions.md"),
            "run_dir": str(paths.run_dir),
            "paper_text_path": str(paths.text_dir / "paper.txt"),
            "first_page_text_path": str(paths.text_dir / "page-1.txt"),
            "pages_dir": str(paths.pages_dir),
            "rendered_pages": str(rendered_pages),
            "card_path": str(paths.card_path),
            "equations_dir": str(paths.equations_dir),
            "title": metadata.title,
            "year": str(metadata.year),
            "page_count": str(metadata.page_count),
            "language_code": args.language,
            "language_label": language_label(args.language),
            "language_instruction": language_instruction(args.language),
            "mode_code": args.mode,
            "mode_instruction": mode_instruction(args.mode),
            "mode_final_checks": mode_final_checks(args.mode, args.language),
        },
    )


def write_manifest(args: CliArgs, paths: PreparedPaths, metadata: PaperMetadata, rendered_pages: int, digest: str) -> None:
    payload = {
        "card_version": 2,
        "pdf_sha256": digest,
        "review": {"status": "pending", "notes": []},
        "source_pdf_name": args.pdf_path.name,
        "run_dir_name": paths.run_dir.name,
        "files": {
            "card": paths.card_path.relative_to(paths.run_dir).as_posix(),
            "agent_prompt": paths.prompt_path.name,
            "pages_dir": paths.pages_dir.name,
            "text_dir": paths.text_dir.name,
            "equations_dir": paths.equations_dir.relative_to(paths.run_dir).as_posix(),
        },
        "title": metadata.title,
        "year": metadata.year,
        "page_count": metadata.page_count,
        "output_language": args.language,
        "output_mode": args.mode,
        "rendered_pages": rendered_pages,
        "status": "prepared",
        "next_step": f"Open agent_prompt.md with an agent that can read the PDF and complete the {args.mode} card.",
        "privacy_note": "This manifest avoids absolute source PDF paths. agent_prompt.md may contain local execution paths.",
    }
    paths.manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prepare(args: CliArgs) -> PreparedPaths:
    args = replace(args, pdf_path=args.pdf_path.absolute(), out_dir=args.out_dir.absolute())
    read_pdf_header(args.pdf_path)
    pdfinfo = require_tool("pdfinfo")
    pdftoppm = require_tool("pdftoppm")
    pdftotext = require_tool("pdftotext")
    metadata = pdfinfo_metadata(args.pdf_path, pdfinfo, pdftotext)
    slug = args.slug if args.slug is not None else slugify(metadata.title)
    paths = make_paths(args.out_dir, slug)
    with args.pdf_path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    try:
        paths.run_dir.mkdir(parents=True)
    except FileExistsError as error:
        raise UsageError(f"run already exists: {paths.run_dir}. Choose a new --slug or --out.") from error
    paths.pages_dir.mkdir(parents=True, exist_ok=True)
    paths.text_dir.mkdir(parents=True, exist_ok=True)
    paths.cards_dir.mkdir(parents=True, exist_ok=True)
    paths.equations_dir.mkdir(parents=True, exist_ok=True)
    rendered_pages = render_pages(args, paths, pdftoppm, metadata.page_count)
    extract_text(args.pdf_path, paths, pdftotext)
    values = scaffold_values(metadata, paths, args, digest)
    paths.card_path.write_text(
        render_template(scaffold_template_name(args.language, args.mode), values),
        encoding="utf-8",
    )
    paths.prompt_path.write_text(agent_prompt(args, paths, metadata, rendered_pages), encoding="utf-8")
    write_manifest(args, paths, metadata, rendered_pages, digest)
    return paths


def main() -> int:
    try:
        args = parse_args(sys.argv)
        paths = prepare(args)
    except UsageError as error:
        print(str(error), file=sys.stderr)
        return 2
    print(f"prepared: {paths.run_dir}")
    print(f"draft card: {paths.card_path}")
    print(f"agent prompt: {paths.prompt_path}")
    print(f"manifest: {paths.manifest_path}")
    print(f"language: {args.language}")
    print(f"mode: {args.mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
