"""Typed contracts for versioned document ingestion and menu evidence candidates."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class DocumentLifecycleState(StrEnum):
    UPLOADED = "UPLOADED"
    VALIDATING = "VALIDATING"
    PARSING = "PARSING"
    EXTRACTED = "EXTRACTED"
    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    INDEXED = "INDEXED"
    ACTIVE = "ACTIVE"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"


_ALLOWED_DOCUMENT_TRANSITIONS: dict[DocumentLifecycleState, frozenset[DocumentLifecycleState]] = {
    DocumentLifecycleState.UPLOADED: frozenset(
        {DocumentLifecycleState.VALIDATING, DocumentLifecycleState.FAILED}
    ),
    DocumentLifecycleState.VALIDATING: frozenset(
        {DocumentLifecycleState.PARSING, DocumentLifecycleState.REJECTED, DocumentLifecycleState.FAILED}
    ),
    DocumentLifecycleState.PARSING: frozenset(
        {DocumentLifecycleState.EXTRACTED, DocumentLifecycleState.FAILED}
    ),
    DocumentLifecycleState.EXTRACTED: frozenset(
        {DocumentLifecycleState.PENDING_REVIEW, DocumentLifecycleState.FAILED}
    ),
    DocumentLifecycleState.PENDING_REVIEW: frozenset(
        {DocumentLifecycleState.APPROVED, DocumentLifecycleState.REJECTED}
    ),
    DocumentLifecycleState.APPROVED: frozenset(
        {DocumentLifecycleState.INDEXED, DocumentLifecycleState.ARCHIVED}
    ),
    DocumentLifecycleState.INDEXED: frozenset(
        {DocumentLifecycleState.ACTIVE, DocumentLifecycleState.ARCHIVED}
    ),
    DocumentLifecycleState.ACTIVE: frozenset(
        {DocumentLifecycleState.SUPERSEDED, DocumentLifecycleState.ARCHIVED}
    ),
    DocumentLifecycleState.REJECTED: frozenset(),
    DocumentLifecycleState.FAILED: frozenset(
        {DocumentLifecycleState.VALIDATING, DocumentLifecycleState.ARCHIVED}
    ),
    DocumentLifecycleState.SUPERSEDED: frozenset({DocumentLifecycleState.ARCHIVED}),
    DocumentLifecycleState.ARCHIVED: frozenset(),
}


def validate_document_transition(
    current: DocumentLifecycleState,
    target: DocumentLifecycleState,
) -> None:
    """Raise ValueError when a document state transition would skip a safety gate."""
    if target not in _ALLOWED_DOCUMENT_TRANSITIONS[current]:
        raise ValueError(f"Invalid document lifecycle transition: {current.value} -> {target.value}")


class DocumentVersionCandidate(BaseModel):
    """Unapproved source metadata; repository persistence is added in a later migration phase."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(min_length=1, max_length=128)
    restaurant_id: str = Field(min_length=1, max_length=128)
    source_filename: str = Field(min_length=1, max_length=255)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    page_count: int = Field(ge=1)
    lifecycle_state: DocumentLifecycleState = DocumentLifecycleState.UPLOADED
    document_type: str = Field(default="menu", min_length=1, max_length=64)
    owner_confirmed_name: str | None = Field(default=None, max_length=200)
    effective_from: datetime | None = None
    effective_until: datetime | None = None
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    approved_by: str | None = Field(default=None, max_length=128)
    approved_at: datetime | None = None

    @model_validator(mode="after")
    def validate_approval_and_interval(self) -> DocumentVersionCandidate:
        if self.lifecycle_state in {
            DocumentLifecycleState.APPROVED,
            DocumentLifecycleState.INDEXED,
            DocumentLifecycleState.ACTIVE,
        } and (not self.approved_by or self.approved_at is None):
            raise ValueError("approved_by and approved_at are required after owner approval")
        if self.effective_from and self.effective_until and self.effective_until <= self.effective_from:
            raise ValueError("effective_until must be later than effective_from")
        return self


class MenuPriceKind(StrEnum):
    FIXED = "fixed"
    FROM_PRICE = "from_price"
    RANGE = "range"
    QUOTE_REQUIRED = "quote_required"
    UNKNOWN = "unknown"


class CandidateReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_CLARIFICATION = "needs_clarification"


class MenuCardCandidate(BaseModel):
    """OCR-derived candidate record; this contract deliberately cannot mark a fact active."""

    model_config = ConfigDict(extra="forbid")

    candidate_id: str = Field(min_length=1, max_length=128)
    document_id: str = Field(min_length=1, max_length=128)
    document_version_id: str = Field(min_length=1, max_length=128)
    page_number: int = Field(ge=1)
    region_id: str = Field(min_length=1, max_length=128)
    crop_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    category_original: str | None = Field(default=None, max_length=300)
    name_original_ar: str | None = Field(default=None, max_length=300)
    name_original_en: str | None = Field(default=None, max_length=300)
    description_original: str | None = Field(default=None, max_length=4000)
    variant_or_size_original: str | None = Field(default=None, max_length=300)
    unit_original: str | None = Field(default=None, max_length=100)
    price_text_original: str | None = Field(default=None, max_length=300)
    price_kind: MenuPriceKind = MenuPriceKind.UNKNOWN
    price_amount_candidate: Decimal | None = Field(default=None, ge=Decimal("0"))
    currency_label_original: str | None = Field(default=None, max_length=32)
    currency_code_approved: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    ocr_confidence: float = Field(ge=0.0, le=1.0)
    field_confidences: dict[str, float] = Field(default_factory=dict)
    review_status: CandidateReviewStatus = CandidateReviewStatus.PENDING
    source_text: str = Field(min_length=1, max_length=8000)
    reviewer_id: str | None = Field(default=None, max_length=128)
    reviewed_at: datetime | None = None

    @field_validator("field_confidences")
    @classmethod
    def validate_field_confidences(cls, value: dict[str, float]) -> dict[str, float]:
        if any(not 0.0 <= confidence <= 1.0 for confidence in value.values()):
            raise ValueError("field confidences must be between 0 and 1")
        return value

    @model_validator(mode="after")
    def validate_candidate_state(self) -> MenuCardCandidate:
        if self.review_status == CandidateReviewStatus.APPROVED and (
            not self.reviewer_id or self.reviewed_at is None
        ):
            raise ValueError("approved candidates require a reviewer and review timestamp")
        if self.price_kind == MenuPriceKind.UNKNOWN and self.price_amount_candidate is not None:
            raise ValueError("unknown price kind cannot carry an amount candidate")
        if self.price_kind == MenuPriceKind.QUOTE_REQUIRED and self.price_amount_candidate is not None:
            raise ValueError("quote-required price cannot carry a fixed amount")
        return self


class OCRRegion(BaseModel):
    """One OCR region with page-relative coordinates and the original recognized text."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=4000)
    bbox_px: tuple[float, float, float, float]
    confidence: float = Field(ge=0.0, le=1.0)
    region_type: Literal["word", "line", "menu_card", "table_cell", "other"] = "line"

    @field_validator("bbox_px")
    @classmethod
    def validate_bbox(cls, value: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = value
        if any(not math.isfinite(coordinate) for coordinate in value):
            raise ValueError("bbox_px coordinates must be finite")
        if min(value) < 0 or x1 <= x0 or y1 <= y0:
            raise ValueError("bbox_px must be a positive-area box with non-negative coordinates")
        return value


class OCRPageResult(BaseModel):
    """Versioned OCR output; source text remains untrusted until human approval."""

    model_config = ConfigDict(extra="forbid")

    page_number: int = Field(ge=1)
    page_width_px: int = Field(gt=0)
    page_height_px: int = Field(gt=0)
    rendered_page_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    language: str = Field(min_length=2, max_length=16)
    engine_name: str = Field(min_length=1, max_length=100)
    engine_version: str = Field(min_length=1, max_length=100)
    regions: list[OCRRegion] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_region_bounds(self) -> OCRPageResult:
        for region in self.regions:
            _, _, x1, y1 = region.bbox_px
            if x1 > self.page_width_px or y1 > self.page_height_px:
                raise ValueError("OCR region bbox_px must fit inside the rendered page")
        return self


class PriceClaimEvidence(BaseModel):
    """Verified price observation passed between canonical data and response verification."""

    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(min_length=1, max_length=128)
    variant_id: str | None = Field(default=None, max_length=128)
    amount: Decimal = Field(ge=Decimal("0"))
    currency_code: str = Field(pattern=r"^[A-Z]{3}$")
    currency_label_original: str = Field(min_length=1, max_length=32)
    price_kind: MenuPriceKind
    source_document_id: str = Field(min_length=1, max_length=128)
    source_document_version_id: str = Field(min_length=1, max_length=128)
    source_page: int = Field(ge=1)
    source_region_id: str = Field(min_length=1, max_length=128)
    evidence_id: str = Field(min_length=1, max_length=128)
