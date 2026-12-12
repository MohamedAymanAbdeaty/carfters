#!/usr/bin/env python3
"""Inspect a candidate PDF without saving it or exposing extracted page text."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import Settings  # noqa: E402
from src.rag.pdf_inspection import PDFInspectionError, PDFInspector  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Local PDF to inspect; no file is copied or indexed")
    args = parser.parse_args()
    try:
        settings = Settings()
        inspector = PDFInspector(
            max_bytes=settings.pdf_max_upload_bytes,
            max_pages=settings.pdf_max_pages,
            max_render_pixels=settings.pdf_max_render_pixels,
            max_render_dpi=settings.pdf_max_render_dpi,
        )
        if args.pdf.stat().st_size > settings.pdf_max_upload_bytes:
            raise PDFInspectionError("PDF exceeds the configured byte limit")
        with args.pdf.open("rb") as source:
            raw = source.read(settings.pdf_max_upload_bytes + 1)
        result = inspector.inspect(raw)
    except (OSError, PDFInspectionError) as exc:
        print(f"PDF inspection failed: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
