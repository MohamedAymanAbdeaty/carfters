"""Response Verification Engine — independent output gate for every customer-facing reply.

Prompt instructions are not runtime enforcement. Every candidate reply (LLM-generated OR
deterministic fallback) passes through `verify_reply()` before it may leave the system.

Checks (each violation names its claim kind so it is traceable):
  1. numeric      — every price/fee/deposit/quantity/date/time must appear in verified evidence
                    (delegates to the B6 `verify_numeric_grounding` engine).
  2. reference    — order/approval IDs and URLs must appear verbatim in evidence.
  3. commitment   — "order confirmed / booked / reserved" claims require status CONFIRMED_BY_OWNER.
  4. discount     — discount / price-reduction claims require evidence that mentions them.
  5. allergen     — allergen-free / safety guarantees are never allowed unless evidence states them.
  6. payment      — "payment / deposit received" claims require evidence that mentions them.

Decision ladder used by callers (`select_verified_reply`):
  candidate PASS -> send candidate
  candidate FAIL -> deterministic fallback PASS -> send fallback
  fallback FAIL  -> fixed abstain message (contains no claims at all)
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from src.agent.executor import verify_numeric_grounding

logger = logging.getLogger(__name__)

ClaimKind = Literal["numeric", "reference", "commitment", "discount", "allergen", "payment"]

CONFIRMED_STATUS = "CONFIRMED_BY_OWNER"

# Fixed abstain messages: zero numbers, zero commitments — always pass verification.
SAFE_ABSTAIN_REPLY: dict[str, str] = {
    "en": "I'd like to make sure I give you accurate information — could you please clarify what you need?",
    "ar": "حابب أتأكد إني أعطيك معلومة دقيقة — ممكن توضحلي شو بتحتاج بالضبط؟",
}


class ClaimViolation(BaseModel):
    kind: ClaimKind
    detail: str


class VerificationResult(BaseModel):
    ok: bool
    violations: list[ClaimViolation] = Field(default_factory=list)


class ReplyDecision(BaseModel):
    """Traceable outcome of the output gate (Pass / Repair-via-fallback / Abstain)."""

    reply: str
    source: Literal["candidate", "fallback", "abstain"]
    candidate_violations: list[ClaimViolation] = Field(default_factory=list)
    fallback_violations: list[ClaimViolation] = Field(default_factory=list)


# Negated / pending phrasing is stripped before commitment detection, so
# "not confirmed yet" or "غير مؤكد بعد" never counts as a confirmation claim.
_NEGATED_COMMITMENT_RE = re.compile(
    r"(?:not|n't|never|cannot|can ?not|could not|before|until|awaiting|pending|upon)\s+(?:\w+\s+){0,3}?"
    r"(?:confirm\w*|book\w*|reserv\w*|approv\w*)"
    r"|(?:غير|مش|مو|ليس|لم\s+يتم|ما\s+تم|ما|بانتظار|قبل|لحين|حتى|تعذر|يتعذر)\s+(?:ال)?(?:تأكيد|مؤكد|تاكيد|موكد|تأكد|حجز|الحجز|موافقة|الموافقة)\w*",
    re.IGNORECASE,
)
_COMMITMENT_RE = re.compile(
    r"\b(?:order\s+(?:is\s+|has\s+been\s+)?(?:now\s+)?confirmed|confirmed\s+your\s+order|is\s+(?:now\s+)?confirmed"
    r"|(?:i|we)(?:'ve|\s+have)?\s+(?:booked|reserved)|(?:has\s+been|is)\s+(?:booked|reserved)"
    r"|order\s+(?:has\s+been\s+)?placed)\b"
    r"|تم\s+(?:ال)?تأكيد|تم\s+تاكيد|طلبك\s+(?:صار\s+)?مؤكد|أكدنا|اكدنا|تأكد\s+طلبك"
    r"|حجزت(?:ه|ها|لك|هالك|لكم)?\b|حجزنا|تم\s+(?:ال)?حجز|تم\s+تسجيل\s+(?:ال)?طلب",
    re.IGNORECASE,
)
_DISCOUNT_RE = re.compile(
    r"\b(?:discount\w*|\d+\s*%\s*off|price\s+(?:cut|reduction)|waiv\w+)\b|خصم|تخفيض|تنزيل\s+(?:ال)?سعر|ببلاش",
    re.IGNORECASE,
)
_ALLERGEN_RE = re.compile(
    r"\b(?:allergen[- ]free|nut[- ]free|gluten[- ]free|dairy[- ]free|free\s+(?:of|from)\s+(?!charge\b)\w+"
    r"|safe\s+for\s+(?:people\s+with\s+)?(?:allerg\w*|celiac)|no\s+(?:nuts|gluten|dairy))\b"
    r"|خال[يٍ]?\s+من|خالية\s+من|آمن(?:ة)?\s+(?:لل|على)|امن(?:ة)?\s+(?:لل|على)|ما\s+في(?:ه|ها)\s+(?:مكسرات|جلوتين|غلوتين)",
    re.IGNORECASE,
)
_PAYMENT_RE = re.compile(
    r"\b(?:payment|deposit)\s+(?:has\s+been\s+|was\s+)?received\b|\b(?:you(?:'ve|\s+have)?\s+paid)\b"
    r"|استلمنا\s+(?:ال)?(?:عربون|دفع|مبلغ)|تم\s+(?:ال)?دفع|وصلنا\s+(?:ال)?عربون",
    re.IGNORECASE,
)
_ID_RE = re.compile(r"\b(?:ORD|APR|ESC|OPS|CAL)-[A-Za-z0-9\-]+\b")
_LOOSE_NUM_RE = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?![\d])")
_URL_RE = re.compile(r"(?:https?://[^\s)]+|/api/invoices/[^\s)]+)")


# Prompt-instruction keys are directives to the model, NOT evidence. They must never
# ground a claim (e.g. a rule saying "never guarantee allergen-free" is not proof of it).
_INSTRUCTION_KEYS = frozenset({"rule", "strict_rule", "note", "reply_language"})


def evidence_only(verified_facts: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in verified_facts.items() if k not in _INSTRUCTION_KEYS}


def _facts_blob(evidence: dict[str, Any]) -> str:
    return json.dumps(evidence, ensure_ascii=False, default=str)


def _evidence_mentions(pattern: re.Pattern[str], blob: str) -> bool:
    return bool(pattern.search(blob))


def verify_reply(candidate: str, verified_facts: dict[str, Any]) -> VerificationResult:
    """Verify every material claim in `candidate` against `verified_facts` (the evidence bundle)."""
    text = (candidate or "").strip()
    if not text:
        return VerificationResult(ok=False, violations=[ClaimViolation(kind="reference", detail="empty reply")])

    evidence = evidence_only(verified_facts)
    blob = _facts_blob(evidence)
    violations: list[ClaimViolation] = []

    # Loose numeric extraction so tokens like "1x" or "30%" in evidence strings still ground "1" / "30".
    evidence_rows: list[dict[str, Any]] = [{"value": evidence}]
    evidence_rows.extend({"value": float(n)} for n in set(_LOOSE_NUM_RE.findall(blob)))
    ok_num, ungrounded = verify_numeric_grounding(text, evidence_rows)
    if not ok_num:
        violations.extend(ClaimViolation(kind="numeric", detail=f"ungrounded number: {u}") for u in ungrounded)

    for ref in _ID_RE.findall(text):
        if ref not in blob:
            violations.append(ClaimViolation(kind="reference", detail=f"unknown id: {ref}"))
    for url in _URL_RE.findall(text):
        if url.rstrip(".,،") not in blob:
            violations.append(ClaimViolation(kind="reference", detail=f"unknown url: {url}"))

    commitment_scan = _NEGATED_COMMITMENT_RE.sub(" ", text)
    m = _COMMITMENT_RE.search(commitment_scan)
    if m and evidence.get("status") != CONFIRMED_STATUS:
        violations.append(ClaimViolation(kind="commitment", detail=f"unauthorized commitment: {m.group(0)}"))

    m = _DISCOUNT_RE.search(text)
    if m and not _evidence_mentions(_DISCOUNT_RE, blob):
        violations.append(ClaimViolation(kind="discount", detail=f"unsupported discount claim: {m.group(0)}"))

    m = _ALLERGEN_RE.search(text)
    if m and not _evidence_mentions(_ALLERGEN_RE, blob):
        violations.append(ClaimViolation(kind="allergen", detail=f"unsupported allergen guarantee: {m.group(0)}"))

    m = _PAYMENT_RE.search(text)
    if m and not _evidence_mentions(_PAYMENT_RE, blob):
        violations.append(ClaimViolation(kind="payment", detail=f"unsupported payment claim: {m.group(0)}"))

    return VerificationResult(ok=not violations, violations=violations)


def safe_abstain_reply(lang: str) -> str:
    return SAFE_ABSTAIN_REPLY["en" if lang == "en" else "ar"]


def select_verified_reply(
    candidate: str | None,
    fallback: str,
    verified_facts: dict[str, Any],
    *,
    lang: str,
) -> ReplyDecision:
    """Fail-closed decision ladder: candidate -> deterministic fallback -> fixed abstain."""
    cand_violations: list[ClaimViolation] = []
    if candidate is not None and candidate.strip() and candidate.strip() != fallback.strip():
        res = verify_reply(candidate, verified_facts)
        if res.ok:
            return ReplyDecision(reply=candidate, source="candidate")
        cand_violations = res.violations
        logger.warning("Output gate blocked LLM candidate: %s", [v.detail for v in res.violations])

    fb_res = verify_reply(fallback, verified_facts)
    if fb_res.ok:
        return ReplyDecision(reply=fallback, source="fallback", candidate_violations=cand_violations)

    logger.error("Output gate blocked deterministic fallback: %s", [v.detail for v in fb_res.violations])
    return ReplyDecision(
        reply=safe_abstain_reply(lang),
        source="abstain",
        candidate_violations=cand_violations,
        fallback_violations=fb_res.violations,
    )
