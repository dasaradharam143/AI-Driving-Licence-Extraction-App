from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

import fitz  # PyMuPDF
from fastapi import HTTPException, status
from PIL import Image, ImageOps

from ..config import settings
from ..schemas import PageContent

logger = logging.getLogger(__name__)

_ocr_engine = None


def _get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR

            _ocr_engine = RapidOCR()
        except Exception as exc:  # pragma: no cover - optional runtime fallback
            logger.warning("RapidOCR unavailable: %s", exc)
            _ocr_engine = False
    return _ocr_engine if _ocr_engine is not False else None


def run_ocr_on_image(image_path: Path) -> str:
    """Run local OCR on a rendered page image and return line-ordered text."""
    engine = _get_ocr_engine()
    if engine is None:
        return ""
    try:
        result, _ = engine(str(image_path))
        if not result:
            return ""
        # Each item in result is [box, text, confidence]
        lines = [item[1].strip() for item in result if len(item) >= 2 and item[1].strip()]
        return "\n".join(lines)
    except Exception as exc:
        logger.warning("OCR failed on %s: %s", image_path.name, exc)
        return ""


def process_document_pages(
    *,
    doc_id: str,
    file_path: Path,
    mime_type: str,
) -> List[PageContent]:
    """Render document pages to PNGs and extract per-page text via PDF text layer + local OCR."""
    page_dir = settings.PAGES_DIR / doc_id
    page_dir.mkdir(parents=True, exist_ok=True)
    pages: List[PageContent] = []

    if mime_type == "application/pdf":
        try:
            pdf = fitz.open(str(file_path))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unable to open PDF document: {exc}",
            ) from exc

        try:
            if pdf.page_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="PDF document has 0 pages.",
                )
            if pdf.page_count > settings.MAX_PDF_PAGES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"PDF exceeds maximum supported page count of {settings.MAX_PDF_PAGES}.",
                )

            for idx in range(pdf.page_count):
                page_num = idx + 1
                page = pdf.load_page(idx)
                # Render at 2.2x zoom (~160 DPI) for sharp display & OCR
                pix = page.get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
                out_path = page_dir / f"page_{page_num}.png"
                pix.save(str(out_path))

                pdf_text = (page.get_text("text") or "").strip()
                ocr_text = run_ocr_on_image(out_path) if len(pdf_text) < 40 else ""
                combined_text = pdf_text if len(pdf_text) >= len(ocr_text) else ocr_text

                pages.append(
                    PageContent(
                        page_number=page_num,
                        width=pix.width,
                        height=pix.height,
                        image_url=f"/api/documents/{doc_id}/pages/{page_num}",
                        ocr_text=combined_text,
                    )
                )
        finally:
            pdf.close()
    else:
        try:
            with Image.open(file_path) as img:
                normalized = ImageOps.exif_transpose(img).convert("RGB")
                # Guard against decompression-bomb huge dimensions while preserving readability
                max_dim = 2600
                if max(normalized.size) > max_dim:
                    normalized.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                out_path = page_dir / "page_1.png"
                normalized.save(str(out_path), format="PNG")
                width, height = normalized.size
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unable to decode uploaded image: {exc}",
            ) from exc

        ocr_text = run_ocr_on_image(out_path)
        pages.append(
            PageContent(
                page_number=1,
                width=width,
                height=height,
                image_url=f"/api/documents/{doc_id}/pages/1",
                ocr_text=ocr_text,
            )
        )

    return pages


def get_page_image_path(doc_id: str, page_number: int) -> Optional[Path]:
    path = settings.PAGES_DIR / doc_id / f"page_{page_number}.png"
    if path.is_file():
        return path
    return None
