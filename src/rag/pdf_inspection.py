"""Bounded, non-mutating PDF inspection and page rendering before OCR/review."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Any

import pymupdf
from pydantic import BaseModel, ConfigDict, Field


class PDFInspectionError(ValueError):
    """Input PDF failed a safe inspection policy; message omits parser internals."""


class PDFPageInspection(BaseModel):
    """Safe page-level properties; page text itself is intentionally not retained here."""

    model_config = ConfigDict(extra="forbid")

    page_number: int = Field(ge=1)
    width_points: float = Field(gt=0)
    height_points: float = Field(gt=0)
    native_text_char_count: int = Field(ge=0)
    embedded_image_count: int = Field(ge=0)


class PDFInspectionManifest(BaseModel):
    """Inspection result suitable for a pending-review registry record."""

    model_config = ConfigDict(extra="forbid")

    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    byte_size: int = Field(gt=0)
    page_count: int = Field(ge=1)
    native_text_char_count: int = Field(ge=0)
    embedded_image_count: int = Field(ge=0)
    is_image_only: bool
    pages: list[PDFPageInspection]


@dataclass(frozen=True, slots=True)
class RenderedPDFPage:
    """Single rendered page; callers must persist it only to private storage."""

    page_number: int
    mime_type: str
    content_sha256: str
    png_bytes: bytes


class PDFInspector:
    """Inspect and render PDFs with explicit byte/page/dimension/pixel bounds.

    This service does not OCR, approve, persist, or make extracted content trustworthy.
    OCR adapters and a human reviewer must operate on the returned page rendering.
    """

    def __init__(
        self,
        *,
        max_bytes: int = 32 * 1024 * 1024,
        max_pages: int = 50,
        max_page_dimension_points: float = 20_000.0,
        max_render_pixels: int = 20_000_000,
        max_render_dpi: int = 300,
    ) -> None:
        if max_bytes < 1 or max_pages < 1 or max_page_dimension_points <= 0:
            raise ValueError("PDF limits must be positive")
        if max_render_pixels < 1 or not 72 <= max_render_dpi <= 600:
            raise ValueError("render limits must be positive and DPI must be between 72 and 600")
        self.max_bytes = max_bytes
        self.max_pages = max_pages
        self.max_page_dimension_points = max_page_dimension_points
        self.max_render_pixels = max_render_pixels
        self.max_render_dpi = max_render_dpi

    def inspect(self, pdf_bytes: bytes) -> PDFInspectionManifest:
        """Validate a byte buffer and report page-level text/image coverage without storing it."""
        if not isinstance(pdf_bytes, bytes) or not pdf_bytes:
            raise PDFInspectionError("PDF is empty or is not a byte buffer")
        if len(pdf_bytes) > self.max_bytes:
            raise PDFInspectionError("PDF exceeds the configured byte limit")
        if b"%PDF-" not in pdf_bytes[:1024]:
            raise PDFInspectionError("Input does not have a valid PDF header")

        document = self._open(pdf_bytes)
        try:
            if document.is_encrypted:
                raise PDFInspectionError("Encrypted PDFs are not accepted for ingestion")
            page_count = document.page_count
            if page_count < 1:
                raise PDFInspectionError("PDF contains no pages")
            if page_count > self.max_pages:
                raise PDFInspectionError("PDF exceeds the configured page limit")

            page_rows: list[PDFPageInspection] = []
            total_text_chars = 0
            total_images = 0
            for index in range(page_count):
                page = document.load_page(index)
                rect = page.rect
                width = float(rect.width)
                height = float(rect.height)
                if (
                    not math.isfinite(width)
                    or not math.isfinite(height)
                    or width <= 0
                    or height <= 0
                    or max(width, height) > self.max_page_dimension_points
                ):
                    raise PDFInspectionError("PDF page dimensions exceed the configured limits")
                text_count = len((page.get_text("text") or "").strip())
                image_count = len(page.get_images(full=True))
                total_text_chars += text_count
                total_images += image_count
                page_rows.append(
                    PDFPageInspection(
                        page_number=index + 1,
                        width_points=width,
                        height_points=height,
                        native_text_char_count=text_count,
                        embedded_image_count=image_count,
                    )
                )

            return PDFInspectionManifest(
                content_sha256=hashlib.sha256(pdf_bytes).hexdigest(),
                byte_size=len(pdf_bytes),
                page_count=page_count,
                native_text_char_count=total_text_chars,
                embedded_image_count=total_images,
                is_image_only=(total_text_chars == 0 and total_images > 0),
                pages=page_rows,
            )
        except PDFInspectionError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize untrusted parser exceptions
            raise PDFInspectionError("PDF inspection failed") from exc
        finally:
            document.close()

    def render_page(self, pdf_bytes: bytes, page_number: int, *, dpi: int = 180) -> RenderedPDFPage:
        """Render one 1-based page to PNG after enforcing image size and DPI bounds."""
        if not isinstance(page_number, int) or page_number < 1:
            raise PDFInspectionError("Page number must be a positive 1-based integer")
        if not isinstance(dpi, int) or not 72 <= dpi <= self.max_render_dpi:
            raise PDFInspectionError("Requested render DPI is outside the configured limit")
        manifest = self.inspect(pdf_bytes)
        if page_number > manifest.page_count:
            raise PDFInspectionError("Requested page does not exist")

        document = self._open(pdf_bytes)
        try:
            page = document.load_page(page_number - 1)
            scale = dpi / 72.0
            width_px = math.ceil(page.rect.width * scale)
            height_px = math.ceil(page.rect.height * scale)
            if width_px * height_px > self.max_render_pixels:
                raise PDFInspectionError("Rendered page exceeds the configured pixel limit")
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            png_bytes = pixmap.tobytes("png")
            return RenderedPDFPage(
                page_number=page_number,
                mime_type="image/png",
                content_sha256=hashlib.sha256(png_bytes).hexdigest(),
                png_bytes=png_bytes,
            )
        except PDFInspectionError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise PDFInspectionError("PDF page rendering failed") from exc
        finally:
            document.close()

    @staticmethod
    def _open(pdf_bytes: bytes) -> Any:
        try:
            return pymupdf.open(stream=pdf_bytes, filetype="pdf")
        except Exception as exc:  # noqa: BLE001 - never expose parser details to callers
            raise PDFInspectionError("Input could not be opened as a PDF") from exc
