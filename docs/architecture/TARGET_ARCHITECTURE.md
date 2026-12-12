# Target Architecture — Document-Grounded WASLA

## Trust and data boundaries

```text
Customer request
    │
    ▼
Existing FastAPI/channel → existing LangGraph + System 1 policy
    │
    ├─ greeting / out of scope → short reply (no restaurant facts)
    ├─ operational request → existing authoritative zone/order/inventory services
    └─ menu question
         │
         ▼
   query intent / alias resolution
         │
         ├─ exact product, size, price → PostgreSQL canonical reviewed row
         └─ descriptive discovery → Qdrant hybrid retrieval (candidate evidence only)
                                │
                                ▼
                 active-document/version revalidation in PostgreSQL
                                │
                                ▼
                   immutable evidence bundle (page/card/crop)
                                │
                                ▼
             response composition → independent claim verification
                      ┌─────────┴─────────┐
                      ▼                   ▼
              verified + cited       abstain / clarify / owner
                      │
                      ▼
                existing output gate
```

## Components

1. **Interaction/orchestration:** current FastAPI, channel adapters, LangGraph, System 1 policy, durable HITL, and trusted Python executor. These remain the only customer/order workflow.
2. **Private document store:** immutable original PDF bytes and derived page/card crops in a private, access-controlled store. Git is not document storage.
3. **Document registry and review:** PostgreSQL records document hashes, restaurant/tenant, effective version, parser/OCR versions, page/region evidence, review history, approval, and active version. Review/activation is owner-only.
4. **Ingestion service:** validate PDF, render pages, OCR Arabic, segment card regions, extract typed candidate fields, measure confidence, and queue uncertain/critical fields for visual review.
5. **Canonical facts:** PostgreSQL stores only reviewed products/aliases/variants/prices and explicit ingredients/allergens with PDF provenance. Price semantics (`fixed`, `from_price`, `range`, `quote_required`, `unknown`) remain distinct. Existing SQLite order/checkpoint/audit data stays in place during initial rollout.
6. **Qdrant:** versioned index of description/category/alias evidence for semantic and lexical discovery. Point payloads contain minimal source/tenant/version/page/region IDs and content references. Qdrant is rebuildable and is not authoritative for exact prices or approvals.
7. **Retrieval/evidence:** hard filters from authenticated context; exact structured lookup for facts; Qdrant for candidate discovery; PostgreSQL revalidation before evidence assembly; no evidence means abstention.
8. **Observability/evaluation:** allowlisted traces, source/version IDs, OCR/index/retrieval metrics, and a manually reviewed gold suite. Existing conversational evals remain separate.

## Version activation protocol

`UPLOADED → VALIDATING → PARSING → EXTRACTED → PENDING_REVIEW → APPROVED → INDEXED → ACTIVE`.

An index build for a pending version is isolated and idempotent. Verify document hash, card/evidence counts, failed/low-confidence items, index point counts, payload filters, and golden retrieval probes before changing the PostgreSQL active-version pointer. If any check fails, leave the previous version active. Revalidate the active version after Qdrant retrieval to handle stale indexes. Keep a tested rollback path.

## Failure behavior

- PostgreSQL unavailable or no active approved menu: no factual menu answer.
- Qdrant unavailable: exact approved structured lookup may still answer a resolved exact query; semantic discovery abstains. Never fall back to invented model knowledge or unapproved JSON fixtures.
- OCR/extraction ambiguity, missing unit/price qualifier, conflict or stale evidence: owner review or clarification.
- Output verifier failure: one constrained repair using the same evidence at most; otherwise fixed non-factual abstention.
- Unavailable operational source (delivery/hours/stock): route to the relevant owner/service; do not source it from menu similarity.

## Rollout boundaries

Use `legacy`, `shadow`, then `enforced` menu modes. Do not activate PDF facts before manual review and owner approval. Shadow mode must not change customer replies, execute tools, or send raw customer prompts to external evaluators. Promote only after exact values, evidence citations, tenant/version filters, and rollback pass the reviewed acceptance suite.
