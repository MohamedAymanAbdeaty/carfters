# Menu PDF Ingestion and Review

## Current input profile

The reviewed user attachment is eight Arabic pages, each a single 1600×2200 image with no native text layer. Cards are arranged in two columns. A text extractor alone cannot ingest this file, and whole-page OCR is not enough to guarantee a correct item-price relationship.

## Pipeline

1. **Receive** through an authorized admin path only; apply file size/page limits, `%PDF-` validation, encryption checks, parsing limits, and private storage. Hash raw bytes. Do not commit source bytes or OCR to Git.
2. **Register** an immutable `MenuDocumentVersion` in `UPLOADED`; capture owner-supplied restaurant identity, source label, effective date and reviewer. Blank PDF metadata is not authoritative metadata.
3. **Inspect/render** pages with a bounded renderer. Record dimensions, page number, native text coverage, image count, render hash, rotation and parser version.
4. **OCR/layout benchmark** Arabic-capable candidates on this actual menu. Preserve block/word/card bounds, text, language, confidence, OCR/model version and crop image references. Compare extraction against human-labeled pages before selecting a default engine.
5. **Segment** page into independent menu cards; keep product name, description, price badge, qualifier and unit together. Detect reading-order/card-boundary uncertainty rather than guessing.
6. **Extract candidates** only: original Arabic, optional reviewed translations/aliases, category, variant, unit, raw price phrase, `price_kind`, candidate Decimal amount, source page/card/crop hash and field confidence.
7. **Validate** required fields, duplicate/conflict candidates, unit/price associations, currency label, `ابتداءً من`, ranges, custom quote language and OCR digit/decimal anomalies. Do not synthesize missing fields.
8. **Review** in a visual queue: render the source crop beside candidate fields; owner may correct, approve, reject, mark ambiguous or request a clearer file. Initial menu cards and all prices/units/currency/ingredient/allergen assertions require review.
9. **Approve and publish** records only after explicit authorized review. Create the searchable index in an isolated pending version; verify counts and retrieval probes; then atomically switch active version. Roll back by restoring the prior active version.

## Lifecycle

`UPLOADED → VALIDATING → PARSING → EXTRACTED → PENDING_REVIEW → APPROVED → INDEXED → ACTIVE`

Explicit failure states: `REJECTED`, `FAILED`, `SUPERSEDED`, `ARCHIVED`. Only `ACTIVE` + approved document facts are answerable. State changes are audited and idempotent; duplicate content hashes must not silently overwrite records.

## Candidate record (illustrative)

```json
{
  "candidate_id": "...",
  "source_document_id": "...",
  "document_version_id": "...",
  "page_number": 4,
  "region_id": "...",
  "crop_sha256": "...",
  "category_original": "...",
  "name_original_ar": "...",
  "description_original": "...",
  "variant_or_size_original": "...",
  "unit_original": null,
  "price_text_original": "ابتداءً من 25 د.ا",
  "price_kind": "from_price",
  "price_amount_candidate": "25.00",
  "currency_label_original": "د.ا",
  "currency_code_approved": null,
  "ocr_confidence": 0.0,
  "field_confidences": {},
  "review_status": "pending"
}
```

The schema is a review candidate, not the active catalogue. `currency_code_approved` stays null until the owner validates the source label mapping. A candidate number is not customer-answerable before review.

## OCR acceptance

Benchmark candidate OCR/layout providers with identical page crops and a manual gold set. Track per-field and per-card precision/recall, exact price/decimal accuracy, card segmentation, wrong-price association, language/character errors, low-confidence review recall, page coverage, processing time and CPU/memory. Record model/license/version. Choose a provider only after the menu-specific results and deployment requirements are reviewed. Human review remains mandatory for uncertain and price-critical rows.
