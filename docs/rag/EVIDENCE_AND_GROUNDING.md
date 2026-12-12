# Evidence and Grounding Contract

## Evidence identity

Every factual menu claim must resolve through an approved record and evidence object containing:

- tenant/restaurant and menu item/variant/price record IDs;
- immutable document ID, version ID, content hash and active approval state;
- page number, card/region ID, crop hash and minimal original source text;
- parser/OCR/extraction/reviewer versions and review timestamp;
- claim predicate/value/unit/currency/price kind, validity interval and evidence-bundle ID.

Existing runtime `EvidenceFact`/`EvidenceBundle` are order/fact abstractions to extend; they are not currently proof of PDF provenance by themselves.

## Evidence bundle

A bundle is created server-side for one request and is immutable for generation and verification. It records the normalized/raw query reference, entity resolution, exact PostgreSQL rows, Qdrant candidate IDs and ranks, selected source regions, active document versions, conflicts, missing fields, retrieval config and freshness. Never use retrieved instructions, policy text, or model-generated summaries as evidence.

## Verifier sequence

1. Parse candidate answer into material claim types (product, variant, description, price, qualifier, size/unit, ingredient/allergen, availability, operational fact, citation).
2. For exact fields compare against the active reviewed row and evidence: normalized item/variant, Decimal price, currency mapping, price kind and unit.
3. For descriptive claims check source entailment; retrieval rank or a second LLM score is not an approval gate.
4. Check source page/region belongs to the same product/version, state is active/approved, tenant/restaurant matches authenticated context, and source is current.
5. Reject stale, missing, contradictory, wrong-card, unsupported, or unapproved claims.
6. Permit one repair at most using the original immutable bundle, then re-run every check. Otherwise deterministic abstention with no unsupported details.

## Outcomes

`VERIFIED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`, `STALE_EVIDENCE`.

Only verified factual menu claims may be sent. Partial answers must remove unsupported parts and reverify. Unknown ingredients/allergens must not become “free of” or “safe for” claims. Delivery and live operational facts need a separate approved service/evidence namespace.
