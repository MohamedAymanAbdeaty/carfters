# Current Architecture — WASLA

**Reviewed:** 2026-12-11 on `arena/37433adc-carfters` after PR #3/main updates.
**Source of truth:** current code; this document is a map, not a claim of production readiness.

## Runtime topology

```text
Telegram / WhatsApp / Console / CLI
                 │
                 ▼
      shared channel handling (src/channels)
                 │
                 ▼
         FastAPI + LangGraph engine
                 │
        ingest / STT → System 1 policy
           ┌─────┼──────────────┐
           ▼     ▼              ▼
  read-only FAQ  chitchat    order / escalation / owner ops
           │                    │
           │        extract → merge draft → deterministic slot gate
           │                    │
           │               customer echo/confirm
           │                    │
           │              planner proposal (untrusted)
           │                    │
           │       plan/phase validation + Python tool executor
           │                    │
           │        fact ledger + owner approval interrupt
           │                    │
           │       dry-run → idempotent MCP effects → verify
           └────────────────────┴───────────────► response
```

The graph is defined in `src/graph/workflow.py`; implementation nodes live in `src/graph/nodes.py`. Per-thread workflow checkpoints use `AsyncSqliteSaver`. Channels share the same inbound/resume functions. Owner decisions are separate from card dispatch and protected with SQLite idempotency/claim state.

## Current menu/question data path

- `data/menu_catalog.json` is a manually authored synthetic fixture (40 records, per `docs/DATA_SOURCE_DECLARATION.md`). It is loaded by `MenuMatcher` in `src/engine/menu_matcher.py`.
- Menu matching uses Arabic normalization, aliases, and fuzzy scores. `read_menu_catalog`/`match_menu` expose catalog data to the inquiry/planner path.
- `PricingEngine` in `src/engine/pricing.py` uses Decimal-safe deterministic arithmetic and expects the matched line’s structured price. Delivery-zone data is a separate JSON source.
- `EvidenceFact` and `EvidenceBundle` in `src/system2/response_verifier.py` carry source IDs/versions and confidence, but current runtime facts are not automatically tied to a reviewed PDF page/card region.
- There is PDF invoice rendering, but no source-menu upload, OCR, layout/card parsing, document registry, review queue, vector index, or PDF retrieval endpoint.

## Persistence and integrations

SQLite WAL is used for LangGraph checkpoints and application ledgers/mirrors including audit, facts, idempotent effects, pending HITL, inventory/order mirrors, and runtime state. Existing Docker Compose runs the API and optional standalone MCP servers with a persistent runtime volume. There is no current PostgreSQL canonical menu database or Qdrant vector store.

Model/STT providers, messaging and Google integrations are configurable with local mirrors/fallbacks. Existing production API authentication, token redaction, trace masking, owner authorization, rate limits, pause switch, and output-verification controls must be preserved.

## Evaluation baseline and limits

Existing tests and the offline routing/agent/DeepEval suites cover synthetic conversations, order logic, HITL containment, and output checks. They do not evaluate Arabic OCR, product-card segmentation, menu-price association, approved-PDF retrieval, or source-page citations. `eval_dataset_200.jsonl` has 200 rows but 86 distinct exact message texts. Those scores are not a production RAG accuracy estimate.

## Explicit non-goals for the first RAG migration

- Do not replace LangGraph or duplicate the channel/agent stack.
- Do not change order/checkpoint/audit SQLite persistence wholesale.
- Do not make vector similarity the price database.
- Do not treat `data/menu_catalog.json` as the uploaded menu without owner-reviewed reconciliation.
- Do not publish the original menu PDF or raw OCR in Git.
