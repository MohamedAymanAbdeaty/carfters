# RAG Security Model

## Assets and boundaries

Assets include original menu PDFs/crops, unpublished OCR, approved menu versions/prices, tenant and restaurant IDs, owner review records, Qdrant payloads, conversation/order state, credentials, and audit data. PDF/OCR/customer content is untrusted input. Canonical approval/identity and price records come from authenticated APIs and PostgreSQL constraints, not the model.

## Mandatory controls

- Authenticate and authorize upload, correction, review, activation, archive and deletion. Enforce tenant/restaurant scope server-side; never trust a query/model payload for scope.
- Validate PDF magic/format, size, page count and encryption; bound CPU, memory, rendering pixels and job retries. Parse/OCR in an isolated worker, not the request process.
- Store source files/crops privately with least privilege, encryption/backup/retention policy. Never commit raw source menu, OCR dumps, secrets, or production customer PII.
- Treat text inside PDFs as data. It cannot alter system policy, approve a document, call tools, or activate records. Escape/untrusted-context wrap all retrieved text.
- Use Qdrant filters for tenant/restaurant/document approval/version, then revalidate candidates against canonical DB before evidence construction. Test filter bypass and IDOR attempts.
- Do not put exact price authority solely in a vector payload. Verify price/version/provenance from canonical records.
- Preserve production `CONSOLE_AUTH_TOKEN`, owner identity, webhook HMAC, CSRF/upload checks, rate limits, token redaction, tracing allowlists, pause switch, HITL and effects idempotency.
- Do not send full PDFs, raw OCR, customer IDs, full conversations or secrets to Langfuse or evaluators. Keep only reviewed bounded identifiers/metrics and comply with consent/data processing.
- Audit state transitions, review/activation, index build/swap, rollback and deletions. Protect append-only audit data and test recovery.

## Threat tests

Test malicious PDF/OCR instructions, corrupt/oversized/encrypted files, price/card swap, forged tenant filter, inactive-version retrieval, unauthorized owner activation, Qdrant stale index, log leakage, accidental external fallback, and attempts to generate an unsupported “allergen-free” or discounted claim.
