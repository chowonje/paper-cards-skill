---
card_version: 2
mode: {{mode_code}}
language: {{language_code}}
pdf_sha256: {{pdf_sha256}}
title: {{title_yaml}}
authors: []
year: {{year}}
source: "TODO: verify source from the PDF first page"
tags: [paper-card]
---

# {{title}}

> Reader Card: start with a readable summary and core structure. Keep detailed verification evidence in `# Evidence Appendix`.

## One-Paragraph Summary

TODO: Summarize the whole paper in one readable paragraph for a first-time reader. Avoid long source quotations and move detailed evidence to the Evidence Appendix. [C1]

## Key Ideas

- TODO [C1]
- TODO [C2]
- TODO [C3]

## Core Formula

TODO: If a formula is central, use short block math or link to `../{{equations_dir_relpath}}/<name>.svg`. Do not place long inline LaTeX inside prose.

## Why It Matters

- TODO

## Memorable Numbers

| Item | Value | Meaning |
|---|---:|---|
| TODO | TODO | TODO |

## Figure/Table At a Glance

- TODO: Explain only the important figures or tables in one or two reader-facing sentences. Put detailed axis, trend, value, and audit notes in the Evidence Appendix.

## Limitations And Cautions

- TODO: Identify a limit of the comparison, split, or assumptions. Flag conflicting results.

---

# Evidence Appendix

## Document Identity

- Title check: TODO
- Author check: TODO
- Source/version check: TODO
- Reading scope: TODO

## Evidence By Claim

| ID | Claim | Scope | Source | Values |
|---|---|---|---|---|
| C1 | TODO | TODO | pdf p.N TODO | TODO |
| C2 | TODO | TODO | pdf p.N TODO | TODO |
| C3 | TODO | TODO | pdf p.N TODO | TODO |

> [!note] Interpretation
> TODO: When needed, separate reviewer interpretation from the authors' claim.

## Formula Evidence

### Equation 1

**Source pages**: pdf p.N

```latex
TODO
```

- Meaning: TODO
- Display choice in the reader card: TODO

## Figure/Table Evidence

### Figure/Table Coverage Ledger

| Source item | PDF page | Included in reader card | Appendix status |
|---|---:|---|---|
| Figure TODO | pdf p.N | TODO | TODO |
| Table TODO | pdf p.N | TODO | TODO |

### Figure TODO

- Panels/axes/legend: TODO
- Trend/representative values: TODO
- Uncertainty: TODO

### Table TODO

- Comparison structure: TODO
- Key rows/columns: TODO
- Uncertainty: TODO

## QA Notes

- Physical PDF page numbers used: TODO
- Figure/Table omissions checked: TODO
- Long source quotations removed: TODO
- Core LaTeX formulas preserved: TODO
- Reader card and Evidence Appendix balance checked: TODO
- Title/authors/key numbers visually spot-checked: TODO
- Performance-claim scope and figure axes/units checked: TODO
- Manual review status: review candidate until human review
