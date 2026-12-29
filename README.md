# paper-cards-skill 2.0

Turn a local paper PDF into a Korean or English Markdown paper card.

Use the local commands below from this checkout. The CLI prepares the PDF, an agent writes the Markdown, and the checker compares the finished card with the same PDF. No API key or model service is needed for preparation and QA.

New Korean study cards cover [Attention](examples/cards/attention-study-v2.md), [BERT](examples/cards/bert-study-v2.md) and [RAG](examples/cards/rag-study-v2.md). Follow a claim ID in the text to open its page on arXiv. The table at the end records what was measured, under which conditions, and where to check it offline.

Default output is a **study card** for learning a paper. Use `full` or `evidence` mode when you want a more detailed card with page-grounded evidence.

## Quick Start

Requirements:

- Node.js 18+
- `uv`
- Poppler tools: `pdfinfo`, `pdftoppm`, `pdftotext`

On macOS:

```bash
brew install poppler
```

Check your setup:

```bash
node bin/paper-cards-skill.js doctor
```

Prepare a paper:

```bash
node bin/paper-cards-skill.js prepare path/to/paper.pdf --out paper-card-runs --slug demo
```

This creates a local run folder:

```text
paper-card-runs/
  demo/
    agent_prompt.md
    run_manifest.json
    cards/demo.md
    pages/page-01.png
    text/paper.txt
    assets/equations/
```

Open `agent_prompt.md` with an agent that can read local files, then let it complete the draft card in `cards/`.

After the card is complete:

```bash
node bin/paper-cards-skill.js qa paper-card-runs/demo/cards/demo.md --paper path/to/paper.pdf --strict
```

Give a second reader the PDF and the card. Ask them to reconstruct the comparison from the labeled rows, columns, footnotes and evaluation split. Record any disagreement in `run_manifest.json` and keep human approval pending until explicitly given. Reusing a run directory is refused to protect work in progress. Choose another `--slug` or `--out` for another pass.

## What V2 checks

- Each new card records the mode, language and SHA-256 of the source PDF. Check the suggested title and year against the first page. A missing PDF title falls back to the filename, and an arXiv identifier supplies the initial submission year.
- The summary and three core ideas refer to entries such as `[C1]` in the claim table. Each entry records a statement, scope, physical page, locator and values. Use the [card specification](skill/prompts/card_spec.md) for both languages.
- The checker rejects empty required sections, dangling references, invalid page ranges, mismatched PDFs, and missing listed numbers or locators on cited pages. It compares decimal results and percentages in reader paragraphs against the cited rows, except in formula and worked-example sections. Give each result paragraph or list item its own references.
- `--strict` requires V2, a matching readable PDF, and zero warnings. A failed check returns a nonzero exit status. For older cards or a Markdown-only preview omit `--strict`. Without `--paper` the checker explicitly reports skipped checks.
- Page text can be noisy or incomplete. Check figures visually. Seeing a number on the right page cannot prove the interpretation or identify the right column. Preserve conflicting readings and keep independent review separate from automatic QA.

## Output Modes

### Study Mode

Default mode:

```bash
node bin/paper-cards-skill.js prepare path/to/paper.pdf --out paper-card-runs
```

Best for:

- first-time learning
- Obsidian notes
- study groups
- quick review before reading the full paper

Card shape:

```text
30-second summary
problem the paper tries to solve
three core ideas
figure-based explanation
formula to remember
concrete example
what this paper does not prove
what you will know after reading
what to read next
claim evidence table
```

### Full / Evidence Mode

For review-heavy notes:

```bash
node bin/paper-cards-skill.js prepare path/to/paper.pdf --mode full --out paper-card-runs
```

Best for:

- seminar prep
- literature review
- lecture prep
- checking claims against the PDF later

Card shape:

```text
Reader Card
Evidence Appendix
page-grounded claims
formulas
figure/table coverage ledger
QA notes
```

## Language

Korean is the default.

For English:

```bash
node bin/paper-cards-skill.js prepare path/to/paper.pdf --language en --out paper-card-runs
```

You can combine language and mode:

```bash
node bin/paper-cards-skill.js prepare path/to/paper.pdf --language en --mode full --out paper-card-runs
```

## What Makes It Different

Most paper tools focus on fast summaries. This workflow focuses on notes that remain checkable.

- Local PDF first
- Markdown output
- Korean or English cards
- PDF page references
- rendered page images for visual checking
- formulas preserved in LaTeX
- figure/table notes in evidence mode
- interpretation separated from author claims
- mechanical QA before sharing

## What Not To Publish

Do not publish the whole `paper-card-runs/` folder. It can contain extracted paper text, rendered pages, and local paths.

Publish only:

- reviewed Markdown cards
- equation images you created yourself, if any

Do not publish:

- source PDFs
- rendered page images
- raw paper figures or tables
- queue files
- local run manifests with private paths
- unreviewed generated cards

## Review before sharing

Generated cards are **review candidates**.

Before sharing or citing a card, check:

- title, authors, year, and source
- important numbers and table values
- figure axes and units
- formulas
- whether claims are scoped to the paper's experiment
- whether interpretation is separate from the paper's claims
- copyright/publication suitability

Mechanical QA can catch missing sections, remaining `TODO`s, some page-reference problems, and formatting issues. It cannot prove that a card is factually correct or legally safe to publish.

## Claude Code / Codex Use

The npm CLI works from Claude Code, Codex, or any local terminal:

```bash
node bin/paper-cards-skill.js prepare path/to/paper.pdf --out paper-card-runs
```

The actual skill instructions live in:

```text
skill/SKILL.md
skill/prompts/card_spec.md
skill/prompts/generation_cautions.md
```

If your agent supports custom skills, copy the `skill/` folder into that agent's skill location.

## Local Install

Copy the skill bundle into a folder:

```bash
node bin/paper-cards-skill.js init --target ./paper-cards-skill
```

Or clone this repository and run the scripts directly:

```bash
uv run skill/scripts/prepare_paper.py path/to/paper.pdf --out paper-card-runs --slug demo
# Complete the card using the instructions in agent_prompt.md.
uv run skill/scripts/qa_check.py paper-card-runs/demo/cards/demo.md --paper path/to/paper.pdf --strict
```

## Repository Contents

- `bin/paper-cards-skill.js`: npm/npx CLI
- `skill/SKILL.md`: paper-card workflow
- `skill/prompts/`: card rules and generation cautions
- `skill/scripts/`: prepare, render, QA, and release hygiene helpers
- `skill/templates/`: Korean and English card scaffolds
- `examples/cards/`: public preview example cards
- `manifest.json`: preview export manifest and residual risks
- `privacy-reviewed-findings.json`: reviewed privacy false-positive records

## Security And Privacy Status

The hygiene records from the earlier preview apply to that snapshot. Run a fresh privacy review before publishing V2.

Known WARN items:

- OPF was not installed, so model-based PII scanning was not run.
- Some paper years, page numbers, and table values can look like phone numbers to simple heuristics.
- Example cards still need human review before being treated as final public examples.
- Untrusted PDFs should be processed in a constrained local environment because Poppler parses the file.

## License

MIT License. See `LICENSE`.

The source papers discussed by example cards keep their own copyright and license terms.
