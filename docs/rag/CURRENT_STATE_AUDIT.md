# WASLA RAG Transformation — Repository Audit

**Audit date:** 2026-12-11
**Repository:** `MohamedAymanAbdeaty/carfters`
**Branch snapshot reviewed:** `arena/37433adc-carfters` after PR #3 was merged
**Scope:** Existing runtime, menu/evidence path, persistence, Docker configuration, evaluation assets, and the user-provided `jordanian_bakery_menu.pdf`. No RAG implementation or production data migration was performed in this audit.

## Executive assessment

WASLA already has a useful deterministic ordering and safety core. It is **not yet a PDF-grounded RAG application**. It currently answers menu questions from a hand-authored JSON catalog and uses an LLM mainly as a planner/extractor/reply composer. The uploaded menu is an eight-page, image-only Arabic PDF, so adding a vector database alone would not make its prices reliable. The project first needs OCR/layout extraction, owner-reviewed structured records with document/page provenance, version lifecycle, and a fail-closed evidence path.

**Recommendation:** retain LangGraph, the current deterministic price/order engine, the approval workflow, and the current safety tests. Add an additive document/menu knowledge subsystem. Use **PostgreSQL as the canonical store for reviewed document versions and structured menu facts** and **Qdrant for retrieval of explanatory text/chunks**. Resolve exact products/variants/prices from approved relational rows linked to PDF evidence—not from vector similarity or generated text. Keep existing SQLite checkpoint/audit/order state during the first migration phases; do not combine a menu RAG project with a wholesale order-database rewrite.

## What exists today

| Concern | Current implementation | RAG implication |
|---|---|---|
| API and channels | FastAPI in `src/api/main.py`; Telegram, WhatsApp, console, and shared inbound handling in `src/channels/` | Preserve channel adapters and use the existing shared LangGraph entry path. |
| Workflow | `src/graph/workflow.py` builds a LangGraph graph with triage, `FAST_INQUIRY`, chitchat, owner operations, escalation, planner/execution, and separate approval/decision nodes. Checkpoints use SQLite WAL. | Add a retrieval service behind the existing inquiry/menu tool boundary; do not bypass route policy, durable HITL, or thread state. |
| Menu and exact pricing | `data/menu_catalog.json` is loaded by `MenuMatcher` in `src/engine/menu_matcher.py`; matching uses aliases and fuzzy scores. `PricingEngine` performs deterministic Decimal-based JOD totals/deposits. | Keep deterministic arithmetic. Replace the *authority/provenance* feeding `MenuMatcher` in controlled stages; do not ask an LLM or Qdrant to calculate a price. |
| Existing menu data | The repository’s own `docs/DATA_SOURCE_DECLARATION.md` says the 40 catalog entries are hand-authored domain fixtures. They have no PDF document ID, page, content hash, approval state, or version. | They are useful regression fixtures, not evidence for the uploaded restaurant menu. Do not silently merge them with the PDF or publish them as its facts. |
| Operational data | Delivery zones, inventory/BOM, orders, bookings, audit facts, HITL claims, and effects use JSON and SQLite WAL mirrors. | Keep separate source-of-truth policies. Delivery fees/coverage and current availability are not menu facts unless an approved source explicitly says so. |
| Evidence/output checks | `src/system2/response_verifier.py` has typed `EvidenceFact`/`EvidenceBundle` and guards numeric, commitment, discount, allergen, payment, and availability claims. `fact_ledger` and numeric grounding are used by the executor. | This is a strong reuse point, but current facts are not a PDF ingestion/retrieval corpus and there is no end-to-end claim→approved-PDF-page citation contract. Extend it; do not describe current checks as complete RAG grounding. |
| PDF capability | PDF generation/invoice handling exists. No menu-PDF ingestion, OCR pipeline, table/card extractor, page crops, review UI, or source document lifecycle was found. | Add a distinct ingestion subsystem. Never confuse generated invoices with ingestion of source menus. |
| Persistence | Runtime/checkpoints/audit currently use SQLite; Docker Compose has the API and optional standalone MCP services plus a persistent runtime volume. | No PostgreSQL or Qdrant service/configuration exists. Add these only for the new document/menu subsystem first; keep migration and rollback bounded. |
| Vector/RAG | No Qdrant, embeddings, hybrid retrieval, reranker, vector payload filter, or RAG evaluation runner exists in the repository. | Build and test the retrieval layer from scratch behind typed interfaces and a feature flag. |
| Evaluation | There are synthetic workflow/routing harnesses, an authored 16-scenario DeepEval plane, and release reports. The routing dataset has 200 rows but only 86 unique exact messages (documented in `docs/EVALUATION.md`). None of these is a manually labeled PDF retrieval benchmark. | Add an independently reviewed, PDF-specific gold set. Do not reuse high workflow scores as evidence that OCR/RAG is accurate. |

## Uploaded PDF inspection

The user-provided file is available to this session as `jordanian_bakery_menu.pdf`; it is **not currently tracked in the repository**. Inspection found:

- 8 pages; PDF 1.4; approximately 1.67 MB.
- Each page has one embedded 1600×2200 image and **zero native extractable text characters** (checked with both pypdf and PyMuPDF text extraction).
- Visual layout is a two-column menu-card grid in Arabic. The pages appear organized into manakeesh/pastries, daily breads/baked goods, croissants/pizza, cakes/tortes, Eastern sweets, cookies/donuts/Western sweets, sandwiches/breakfast, and drinks/add-ons.
- The visible price labels use `د.ا`. Preserve that exact source label; normalize to ISO `JOD` only after an owner-approved currency mapping.
- Some cards use wording such as `ابتداءً من` (“starting from”), not a single fixed price. Model price semantics (`fixed`, `from`, `range`, `quote-required`) and never flatten a starting price to an exact price.
- Page metadata (title, author, dates) is blank. The visible header does not establish an accountable restaurant identity or document version/effective date. Obtain owner confirmation before production activation.
- Descriptions are short and do not amount to a complete ingredient/allergen declaration. Absence of an allergen term is not evidence of allergen absence; allergy requests need the existing safety escalation path.

The session artifact SHA-256 is `44450a99cbb2a67791b6fb779259ed0ffd2dd75026e49a71e5a5511f8021216f`; the PDF was not copied into Git. Store source PDFs in private, access-controlled document storage; keep only approved metadata and test-safe fixtures in the repository.

## Main correctness and security risks

1. **Wrong authority:** existing JSON menu fixtures are explicitly synthetic and lack provenance. A successful fuzzy match or existing `EvidenceBundle` cannot prove that a fact came from the uploaded PDF.
2. **Scanned document:** text extraction returns nothing. OCR must preserve page and card geometry; a plain whole-page OCR transcript can pair a price with the wrong product in a two-column layout.
3. **Price ambiguity:** OCR may confuse digits/decimals, and `ابتداءً من` is a price qualifier. A wrong product/variant/unit association is as harmful as a wrong number.
4. **Unverified metadata:** restaurant identity, effective date, currency normalization, serving/unit semantics, ingredient/allergen disclosures, and active version need human confirmation.
5. **Stale or cross-document facts:** current code has no document approval/version filters, tenant-aware document registry, or active-version switch.
6. **Overstated evaluation:** synthetic order/routing/DeepEval cases do not measure OCR, retrieval Recall@K, source-page correctness, or PDF claim entailment.
7. **Operational fact leakage:** a “PDF-only” menu rule must not force the system to invent delivery, hours, or real-time availability from the menu. Those facts require their own approved operational sources; otherwise abstain or route to a human.

## Recommended target design

1. **Private source registry:** upload immutable PDF bytes to private storage; create a metadata record with hash, tenant/restaurant, uploader, document class, parser version, state, and owner approval. Never commit the customer menu PDF to Git.
2. **Vision-first extraction:** render pages, detect menu cards/regions, OCR Arabic, preserve coordinates and original image crops, extract product/description/price as a single reviewed region. Benchmark Arabic OCR/layout candidates on this exact scan before choosing a production stack.
3. **Human approval:** show extracted card, page crop, OCR confidence, parsed price and semantic qualifier; require human review for low confidence, ambiguous unit/price association, every initial price, and conflicts. No automatic activation.
4. **PostgreSQL canonical menu:** reviewed products, aliases, variants, price semantics, raw price text, approved currency, document/page/region evidence, and version lifecycle. Keep existing SQLite order/checkpoint/audit subsystem in place initially.
5. **Qdrant retrieval index:** index versioned descriptive chunks and aliases for discovery; include tenant/restaurant/document/version/page/region and approval metadata. Dense + lexical/hybrid retrieval may locate evidence but cannot establish exact price or truth. Re-check every selected point against the active PostgreSQL version.
6. **Evidence-first response path:** route menu questions to hybrid retrieval plus structured record lookup, build a provenance-bearing evidence bundle, generate a constrained response, verify every material claim and citation, then send or deterministically abstain. For price queries, return only a reviewed canonical price tied to active PDF evidence.
7. **Gradual rollout:** build an offline PDF gold set, shadow the existing JSON path, compare and review disagreements, enable the RAG path for internal users, then promote only after gates pass. Keep feature-flag rollback.

## Blocking owner/product decisions

Before a document is activated, confirm: (a) the restaurant/legal display identity and that this PDF is its approved current menu; (b) effective date/version; (c) `د.ا`→`JOD` mapping; (d) item units/servings and all `starting from`/custom-quote semantics; (e) whether separate approved PDFs define ingredients/allergens, delivery, opening hours, or availability; and (f) who may review and activate menu versions. Unconfirmed values must remain pending review, not be guessed.

## Baseline conclusion

The most valuable first implementation is **not “add Qdrant and prompt the model not to hallucinate.”** It is to make a source-controlled, owner-approved menu evidence pipeline, then use Qdrant as one retrieval mechanism inside it. The engineering prompt in [`MASTER_PROMPT.md`](MASTER_PROMPT.md) encodes that order, the current repository constraints, acceptance gates, and the staged migration plan.
