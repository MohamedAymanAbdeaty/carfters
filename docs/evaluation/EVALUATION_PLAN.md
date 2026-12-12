# PDF RAG Evaluation Plan

## Scope separation

Keep current routing/agent/DeepEval suites as workflow regressions. They do not measure OCR, PDF extraction, Qdrant retrieval, active-version filters, citations, or RAG answer support. Publish a separate report for the menu corpus.

## Gold set

Create manually reviewed, test-safe samples from approved page/card records. Do not use a model judge to generate the answer key. Avoid including the full copyrighted menu or source scans in public fixtures. Split by product/card or page and keep document/parser/index/model versions in metadata.

Each case: query; language; intent; answerability; expected item/variant/unit; exact price/qualifier/currency if applicable; expected evidence/document/page/region IDs; expected claims/citations; abstain/clarify policy; severity; reviewer; gold-set version.

Include Arabic, English, Arabizi and spelling/number variants; exact names, variants, descriptions and prices; custom/from-price; ambiguous/missing products; unsupported allergens; wrong price/size/card association; OCR digit/decimal corruption; contradictory/inactive documents; injection in user/PDF text; tenant/version filtering; operational questions outside the menu source.

## Metrics

**Ingestion:** parse/render/page coverage, OCR language and region coverage, product-card precision/recall, exact amount/decimal, item-price association, unit/currency/price-kind accuracy, reviewer catch rate for low-confidence cases, duplicates/conflicts.

**Retrieval:** Recall@K, Precision@K, MRR, nDCG@K, item/variant resolution, correct source page and active version, cross-tenant/inactive-document retrieval, latency. Report exact lookup, dense, lexical, hybrid and optional reranker separately.

**Generation/verification:** supported-claim precision/recall, unsupported factual claim rate, exact product/variant/price/currency/qualifier correctness, citation-to-page correctness, correct abstention, contradiction rate, allergen false-safe rate, language/relevance. Separate deterministic checks from optional LLM judge metrics.

**Security/operations:** unapproved/inactive retrieval = 0; cross-tenant access = 0; unsupported price claim = 0; pre-approval write = 0; activation without owner review = 0; rollback and audit completeness.

## Release interpretation

Targets are proposals until a real reviewed gold set is measured. Do not claim success without denominators, document hash/version, code commit, OCR/parser/embedding/model versions, failed examples, latency/cost, and confidence intervals where appropriate. A tiny fixture proves code paths, not production reliability.
