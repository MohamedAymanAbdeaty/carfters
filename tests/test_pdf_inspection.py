from __future__ import annotations

import pymupdf
import pytest

from contracts.rag import (
    CandidateReviewStatus,
    DocumentLifecycleState,
    MenuCardCandidate,
    MenuPriceKind,
    OCRPageResult,
    OCRRegion,
    validate_document_transition,
)
from src.rag.pdf_inspection import PDFInspectionError, PDFInspector


def _make_pdf(*, pages: int = 1, native_text: bool = False, embedded_image: bool = False) -> bytes:
    document = pymupdf.open()
    for index in range(pages):
        page = document.new_page(width=720, height=990)
        if native_text:
            page.insert_text((40, 60), f"Test page {index + 1}")
        if embedded_image:
            pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 32, 32), False)
            pixmap.clear_with(255)
            page.insert_image(page.rect, stream=pixmap.tobytes("png"))
    result = document.tobytes()
    document.close()
    return result


def test_inspector_detects_image_only_scan_and_hashes_source() -> None:
    raw = _make_pdf(embedded_image=True)
    manifest = PDFInspector().inspect(raw)
    assert manifest.page_count == 1
    assert manifest.is_image_only
    assert manifest.native_text_char_count == 0
    assert manifest.embedded_image_count == 1
    assert len(manifest.content_sha256) == 64


def test_inspector_reports_native_text_without_retaining_it() -> None:
    manifest = PDFInspector().inspect(_make_pdf(native_text=True))
    assert not manifest.is_image_only
    assert manifest.native_text_char_count > 0
    assert manifest.pages[0].native_text_char_count > 0


def test_inspector_rejects_bad_header_empty_and_oversized_input() -> None:
    inspector = PDFInspector(max_bytes=1024)
    for payload in (b"", b"not a pdf"):
        with pytest.raises(PDFInspectionError):
            inspector.inspect(payload)
    with pytest.raises(PDFInspectionError, match="byte limit"):
        inspector.inspect(b"%PDF-" + b"x" * 2048)


def test_inspector_enforces_page_limit_and_page_dimensions() -> None:
    with pytest.raises(PDFInspectionError, match="page limit"):
        PDFInspector(max_pages=1).inspect(_make_pdf(pages=2))

    huge_doc = pymupdf.open()
    huge_doc.new_page(width=25_000, height=100)
    huge_bytes = huge_doc.tobytes()
    huge_doc.close()
    with pytest.raises(PDFInspectionError, match="dimensions"):
        PDFInspector().inspect(huge_bytes)


def test_render_page_is_bounded_and_returns_image_digest() -> None:
    raw = _make_pdf(embedded_image=True)
    rendered = PDFInspector().render_page(raw, 1, dpi=120)
    assert rendered.mime_type == "image/png"
    assert rendered.png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(rendered.content_sha256) == 64
    with pytest.raises(PDFInspectionError, match="does not exist"):
        PDFInspector().render_page(raw, 2)
    with pytest.raises(PDFInspectionError, match="pixel limit"):
        PDFInspector(max_render_pixels=1000).render_page(raw, 1, dpi=180)
    with pytest.raises(PDFInspectionError, match="DPI"):
        PDFInspector().render_page(raw, 1, dpi=601)


def test_document_lifecycle_cannot_skip_review_or_indexing() -> None:
    validate_document_transition(DocumentLifecycleState.UPLOADED, DocumentLifecycleState.VALIDATING)
    validate_document_transition(DocumentLifecycleState.INDEXED, DocumentLifecycleState.ACTIVE)
    with pytest.raises(ValueError, match="Invalid document lifecycle"):
        validate_document_transition(DocumentLifecycleState.UPLOADED, DocumentLifecycleState.ACTIVE)
    with pytest.raises(ValueError, match="Invalid document lifecycle"):
        validate_document_transition(DocumentLifecycleState.PENDING_REVIEW, DocumentLifecycleState.ACTIVE)


def test_price_candidate_keeps_starting_price_semantics_and_is_pending() -> None:
    candidate = MenuCardCandidate(
        candidate_id="candidate-1",
        document_id="doc-1",
        document_version_id="version-1",
        page_number=4,
        region_id="page-4-card-3",
        crop_sha256="a" * 64,
        name_original_ar="تورتة مناسبات",
        price_text_original="ابتداءً من 25 د.ا",
        price_kind=MenuPriceKind.FROM_PRICE,
        price_amount_candidate="25.00",
        currency_label_original="د.ا",
        ocr_confidence=0.82,
        source_text="تورتة مناسبات — ابتداءً من 25 د.ا",
    )
    assert candidate.review_status == CandidateReviewStatus.PENDING
    assert candidate.price_kind == MenuPriceKind.FROM_PRICE
    assert candidate.currency_code_approved is None

    with pytest.raises(ValueError, match="cannot carry an amount"):
        MenuCardCandidate(
            candidate_id="candidate-2",
            document_id="doc-1",
            document_version_id="version-1",
            page_number=1,
            region_id="r1",
            crop_sha256="b" * 64,
            price_kind=MenuPriceKind.UNKNOWN,
            price_amount_candidate="2.00",
            ocr_confidence=0.5,
            source_text="2.00",
        )


def test_ocr_regions_validate_bounding_boxes() -> None:
    with pytest.raises(ValueError, match="positive-area"):
        OCRRegion(text="كنافة", bbox_px=(10, 10, 10, 20), confidence=0.9)
    with pytest.raises(ValueError, match="finite"):
        OCRRegion(text="كنافة", bbox_px=(0, 0, float("nan"), 20), confidence=0.9)

    region = OCRRegion(text="كنافة", bbox_px=(5, 5, 20, 20), confidence=0.9)
    page = OCRPageResult(
        page_number=1,
        page_width_px=100,
        page_height_px=100,
        rendered_page_sha256="c" * 64,
        language="ar",
        engine_name="test",
        engine_version="0",
        regions=[region],
    )
    assert page.regions == [region]
    with pytest.raises(ValueError, match="fit inside"):
        OCRPageResult(
            page_number=1,
            page_width_px=100,
            page_height_px=100,
            rendered_page_sha256="c" * 64,
            language="ar",
            engine_name="test",
            engine_version="0",
            regions=[OCRRegion(text="كنافة", bbox_px=(5, 5, 120, 20), confidence=0.9)],
        )
