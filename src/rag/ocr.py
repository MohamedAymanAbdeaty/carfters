"""Provider contracts for OCR/layout benchmarking; no engine is trusted by default."""

from __future__ import annotations

from typing import Protocol

from contracts.rag import OCRPageResult


class ArabicOCRProvider(Protocol):
    """An injectable OCR provider; implementations must return versioned page regions."""

    name: str
    version: str

    def recognize_page(
        self,
        png_bytes: bytes,
        *,
        page_number: int,
        language_hints: tuple[str, ...] = ("ar", "en"),
    ) -> OCRPageResult:
        """Recognize a single rendered page without deciding approval or canonical facts."""
        ...
