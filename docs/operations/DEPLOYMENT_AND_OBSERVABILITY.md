# RAG Deployment and Observability Plan

## Development topology

Use the existing modular app. Add PostgreSQL and Qdrant as isolated local Compose services with pinned compatible versions, health checks, persistent named volumes, and environment configuration. Bind developer ports to loopback only. Do not treat development defaults as production security. Keep current SQLite checkpoints/order/audit data and volume unchanged until a separately reviewed migration is justified.

## Production requirements

- Private object storage for original PDFs and crops; private PostgreSQL for canonical docs/menu/evidence; private Qdrant service with network isolation, TLS/API-key, persistent storage, snapshot/restore and tested recovery.
- Only the API/worker may reach Qdrant/Postgres. No public unauthenticated vector/database port.
- Explicit worker timeouts, page/pixel/OCR limits, bounded retries and dead-letter/review state. Do not add a queue until measured work volume requires it.
- Health/readiness must distinguish API, SQLite workflow, PostgreSQL, Qdrant, active document/version and index completeness. If menu evidence is unavailable, menu-answer path fails closed.
- Back up source files, PostgreSQL and Qdrant snapshots with a tested restore/version-rebuild procedure. Qdrant must be reproducible from PostgreSQL + approved source chunks.
- Feature flag `MENU_KNOWLEDGE_MODE=legacy|shadow|enforced`, emergency disable and previous-version rollback.

## Traces and metrics

Use existing OpenTelemetry/Langfuse masking. Record bounded request correlation, pseudonymous tenant/restaurant, intent, document/version IDs, retrieval filter/version, ranks, selected evidence IDs, model/parser/OCR/embedding versions, latency/cost, verifier outcome and abstention reason. Avoid raw query text and source text unless consent and retention policy explicitly allow it.

Monitor upload/parse/OCR failures, review backlog, confidence distribution, active version, expected-vs-indexed point counts, index age/drift, retrieval latency, answer abstention, citation and price verification failures, and resource/cost budgets.

## Runbooks to add before production

Document upload/retry, owner review, partial ingestion cleanup, index rebuild, activation/rollback, source deletion/retention, Qdrant snapshot/restore, Postgres backup/restore, OCR-provider outage, and safe degraded operation. Include commands, permissions, expected evidence and rollback verification.
