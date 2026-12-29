# Project State

## 2026-12-30 · V2.0 local validation

- Based on `main` at `c95092d9e5f38da7af0a545782868680f039c599`. The V2 changes are local and unpublished.
- Preparation records a PDF digest, protects existing runs and supplies V2 study, full and evidence templates in both languages. Each draft starts with human review pending.
- In the local npm bundle, ran `prepare` on each original, rejected each incomplete draft, then checked the completed study cards with `node bin/paper-cards-skill.js qa <card> --paper <pdf> --strict`. All three passed without warnings.
- [Attention](../examples/cards/attention-study-v2.md) · arXiv 1706.03762v7 · 15 pages · C1–C10. Page 8 gives 41.8 BLEU in Table 2 and 41.0 in §6.1 for English to French. The cause remains unresolved.
- [BERT](../examples/cards/bert-study-v2.md) · arXiv 1810.04805v2 · 16 pages · C1–C7. Pages 4, 7 and 16 distinguish target selection from masking and test ensembles from single models and development scores.
- [RAG](../examples/cards/rag-study-v2.md) · arXiv 2005.11401v4 · 19 pages · C1–C13. Pages 1–2, 5–6 and 18 distinguish the standard TriviaQA split from TQA-Wiki. Standard EM favors DPR over both RAG variants.
- An independent AI reader checked the 30 claims, worked examples and comparison conditions against the originals. The CLI matched 22 listed numeric entries on cited pages. All 30 example links match their edition and page.
- The CLI rejected a mismatched or missing PDF, changed score or version, misplaced abstract or table, zero page, empty scope and dangling citation. Repeating preparation preserved each completed card.
- Human review and publication checks remain pending. These checks cover reported results and citations. They do not reproduce model training or measure reader comprehension.

## 2026-06-29

- `prepare` now supports `--mode study|evidence|full`.
- Default output mode is `study`, producing a learner-facing card without `# Evidence Appendix`.
- `full` and `evidence` modes preserve the previous review/audit card shape with Reader Card, Evidence Appendix, Figure/Table Coverage Ledger, and QA Notes.
- `PAPER_CARD_MODE` can set the default mode for direct script usage.
- Mechanical QA auto-detects study cards and checks study headings without requiring the Evidence Appendix ledger.
- Full/evidence scaffolds now mark the Reader Card region before the Evidence Appendix.
- Study scaffolds include a short glossary before central formulas to reduce first-reader friction.
- `pro-review/` is ignored because it is a local/private evaluation packet, not a release artifact.
