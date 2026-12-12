# RAG Design — Approved Menu Evidence

## Scope

This service answers menu-domain questions from owner-approved active restaurant PDFs. It complements, rather than replaces, current channel routing, order execution, safety policy, and deterministic price arithmetic.

## Source authorities

| Fact domain | Authority | If absent or stale |
|---|---|---|
| Menu identity, description, category, variants, price | Reviewed structured record linked to active approved PDF page/card | Clarify/abstain |
| Delivery area/fee | Existing approved delivery-zone source | Ask owner; never infer from menu |
| Stock, booking, order/payment state | Existing authorized business service | Report unavailable or escalate |
| Ingredients/allergens | Explicit approved statement only | State not documented and route allergy risk to owner |
| Hours/promotions/preparation promises | Separate approved current source | Abstain/escalate |

## Retrieval path

1. Use authenticated application context to resolve tenant and restaurant; never take either from user text or a model-supplied filter.
2. Classify the request as menu, order/operational, greeting, or unsupported. Keep domain policies separate.
3. Preserve the raw query. Produce search-only Arabic normalization and optional reviewed alias expansion.
4. Resolve exact product/variant aliases against PostgreSQL. Use structured values for exact prices.
5. For descriptive discovery, query Qdrant with mandatory tenant/restaurant/approved document/current-version filters. Evaluate dense and lexical retrieval separately; add fusion/reranking only after measured benefit.
6. Revalidate every candidate's document/version/approval/page/region and associated menu record from PostgreSQL.
7. Assemble an immutable evidence bundle with query, selected facts, exact source text/crop reference, page/card IDs, source hashes, versions, and conflict/missing fields.
8. Generate only from allowed facts, verify every material claim, cite sources internally, and return verified answer or deterministic abstention.

## Price policy

Price requests are not answered by Qdrant score. Resolve `(item, variant/size, unit)` to one owner-reviewed `MenuPrice`. Validate its `price_kind`, Decimal amount, currency mapping, effective version and source page. Preserve display qualifiers such as `ابتداءً من`. Do not infer that an amount is for a tray, piece, kilogram, or serving without evidence. Existing `PricingEngine` remains the only arithmetic engine and receives verified active prices plus a fact/source reference.

## Qdrant collection boundary

Use a versioned named collection with dense vectors configured from the selected embedding model; consider sparse lexical vectors only after evaluation. Point identity is deterministic from tenant, restaurant, document-version, region/chunk and embedding version. Payloads should contain tenant/restaurant/document/version/hash/approval/page/region/chunk type/record IDs/language/content hash/parser version/embedding version. Keep unnecessary customer data and canonical exact prices out of vector payloads.

Qdrant is an index and may be deleted/rebuilt. PostgreSQL is the authority for document state, record values, approval and active version. Do not mark an index active solely because upsert returned success.

## Abstention and verification

Use the current `EvidenceBundle` and response gate as integration points, extending them with PDF source page/region, content hash, record ID, review/activation state and evidence-set version. Exact price/currency/unit/qualifier validation is deterministic. Descriptive claims require support by the selected source, not merely semantic similarity. If evidence is insufficient, stale, unapproved, conflicting, wrong-item or wrong-page, answer with no factual claim and request clarification or owner review. Limit repair to one attempt against the same evidence.
