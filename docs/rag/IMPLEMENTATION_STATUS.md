# WASLA RAG implementation status

**Updated:** 2026-12-11
**Branch:** `arena/37433adc-carfters`
**Scope:** A safe, non-activating first code increment; not a production RAG release.

## Implemented in this increment

- Added bounded PDF inspection and page rendering with configurable upload-byte, page-count, page-dimension, render-pixel, and DPI limits.
- The inspector validates the PDF header, rejects encrypted/empty/over-limit documents, computes hashes, and reports only metadata and text/image counts. It does not return or persist extracted page text.
- Added a local CLI (`scripts/inspect_menu_pdf.py`) that reads at most the configured byte cap and emits the safe inspection manifest.
- Added typed lifecycle, OCR page/region, pending menu-candidate, and source-linked price-evidence contracts. OCR output and candidates remain untrusted/pending; transitions cannot skip review and indexing gates.
- Added an injectable OCR provider protocol only. No OCR engine has been selected or called.
- Added automated tests for PDF inspection/render bounds and contract validation.

## Explicitly not implemented

- No uploaded/owner-confirmed source PDF was ingested in this increment. The user-provided menu PDF remains outside Git/private document storage.
- No OCR, Arabic transcription, card/price extraction, human review UI, approval, or production activation.
- No PostgreSQL schema/migrations, private object storage, ingestion worker/queue, Qdrant index, embeddings, retrieval, reranking, or RAG answer path.
- Existing `data/menu_catalog.json` remains synthetic domain/test data; the current application has not been switched to PDF-backed menu authority.
- No changes to LangGraph orchestration, planner/executor, order flow, approval dispatch, or side effects.
- No production readiness, retrieval-quality, OCR-quality, or latency claim is made.

## Verification performed

- `pytest -q tests/test_pdf_inspection.py`: **8 passed** against PyMuPDF 1.28.2.
- `pytest -q --ignore=tests/evals/test_microcraft_evals.py`: **194 passed, 1 skipped**. The isolated DeepEval module was excluded because the optional `deepeval` package is not installed.
- Ruff checks passed for the new/modified Python modules and tests; `git diff --check` passed.
- The CLI was exercised on a generated synthetic one-page PDF and emitted a metadata-only manifest. No menu document or OCR content was used.
- Full unfiltered test collection remains blocked solely by the missing optional DeepEval dependency; this is not a claim that the DeepEval module or external LLM judge ran.

## Next safe gates

1. Confirm a secure private-PDF transfer path and owner identity/effective-version metadata; do not substitute JSON or web data.
2. Benchmark Arabic OCR/layout candidates on the source PDF in a private, non-logging environment; retain page/crop provenance and require human review for every initial menu card.
3. Design a reviewed PostgreSQL schema/migration strategy and private storage policy before building ingestion persistence.
4. Implement retrieval/indexing only for approved records, then add fail-closed evidence verification and a separately reviewed PDF-specific evaluation set.
5. Keep the existing app/menu/order path unchanged until shadow and regression checks pass and the owner explicitly approves staged activation.
