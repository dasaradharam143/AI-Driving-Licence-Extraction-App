from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, File, Header, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse

from .. import db
from ..config import settings
from ..schemas import (
    DocumentResponse,
    DrivingLicenceExtraction,
    FormRecordPayload,
    PageContent,
    SampleInfo,
    SavedRecordSummary,
    SaveFormResponse,
    ValidationIssue,
)
from ..security import generate_document_id, rate_limiter, validate_safe_id, validate_uploaded_file
from ..services.document_processor import get_page_image_path, process_document_pages
from ..services.fallback_service import extract_with_local_ocr
from ..services.gemini_service import extract_with_gemini
from ..services.rag_service import build_document_chunks

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["documents"])


SAMPLES_CATALOG: List[SampleInfo] = [
    SampleInfo(
        id="sample-uk-pdf",
        title="UK Photocard Driving Licence (2-Page PDF)",
        description="Front & back multi-page PDF with UK categories (AM, A, B1, B) and Page 2 restriction codes.",
        filename="sample_uk_driving_licence.pdf",
        mime_type="application/pdf",
    ),
    SampleInfo(
        id="sample-india-png",
        title="Indian Union Driving Licence (Card Scan PNG)",
        description="Single-page scanned PNG licence card (Karnataka RTO) testing image OCR & extraction.",
        filename="sample_india_dl_card.png",
        mime_type="image/png",
    ),
]


def _resolve_api_key(header_key: Optional[str]) -> str:
    if header_key and header_key.strip():
        return header_key.strip()
    return settings.GEMINI_API_KEY


def _ingest_and_extract(
    *,
    filename: str,
    mime_type: str,
    content: bytes,
    api_key: str,
) -> DocumentResponse:
    doc_id = generate_document_id()
    ext = Path(filename).suffix.lower() or ".bin"
    storage_path = settings.UPLOAD_DIR / f"{doc_id}{ext}"
    storage_path.write_bytes(content)

    pages = process_document_pages(doc_id=doc_id, file_path=storage_path, mime_type=mime_type)

    provider = "local-ocr"
    extraction: DrivingLicenceExtraction

    if api_key:
        try:
            extraction, pages = extract_with_gemini(doc_id=doc_id, pages=pages, api_key=api_key)
            provider = f"gemini:{settings.GEMINI_MODEL}"
        except Exception as exc:
            logger.warning("Gemini extraction failed, falling back to local OCR: %s", exc)
            extraction = extract_with_local_ocr(pages)
            provider = "local-ocr (gemini-fallback)"
    else:
        extraction = extract_with_local_ocr(pages)

    chunks = build_document_chunks(pages, extraction)
    created_at = db.save_document(
        doc_id=doc_id,
        filename=filename,
        mime_type=mime_type,
        file_size=len(content),
        storage_path=str(storage_path),
        pages=pages,
        chunks=chunks,
        extraction=extraction,
        extraction_provider=provider,
    )

    return DocumentResponse(
        document_id=doc_id,
        filename=filename,
        mime_type=mime_type,
        file_size=len(content),
        page_count=len(pages),
        extraction_provider=provider,
        created_at=created_at,
        pages=pages,
        extraction=extraction,
        saved_record=None,
        saved_at=None,
        edited_fields=[],
    )


def _parse_date_flexible(raw: str) -> Optional[datetime]:
    s = raw.strip()
    if not s:
        return None
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def validate_form_record(record: FormRecordPayload) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []

    if not record.full_name:
        issues.append(ValidationIssue(field="full_name", severity="error", message="Full Name is required before saving."))
    if not record.licence_number:
        issues.append(ValidationIssue(field="licence_number", severity="error", message="Driving Licence Number is required before saving."))
    elif not re.fullmatch(r"[A-Za-z0-9 /-]{5,40}", record.licence_number):
        issues.append(
            ValidationIssue(
                field="licence_number",
                severity="warning",
                message="Licence number contains unusual characters; please verify against the document.",
            )
        )

    dob = _parse_date_flexible(record.date_of_birth)
    doi = _parse_date_flexible(record.date_of_issue)
    doe = _parse_date_flexible(record.date_of_expiry)

    for fname, raw_val, parsed in [
        ("date_of_birth", record.date_of_birth, dob),
        ("date_of_issue", record.date_of_issue, doi),
        ("date_of_expiry", record.date_of_expiry, doe),
    ]:
        if raw_val and parsed is None:
            issues.append(
                ValidationIssue(
                    field=fname,
                    severity="warning",
                    message=f"Could not parse '{raw_val}' as a standard date (DD/MM/YYYY or YYYY-MM-DD).",
                )
            )

    if dob and doi and doi <= dob:
        issues.append(
            ValidationIssue(
                field="date_of_issue",
                severity="error",
                message="Date of Issue cannot be on or before Date of Birth.",
            )
        )
    if doi and doe and doe <= doi:
        issues.append(
            ValidationIssue(
                field="date_of_expiry",
                severity="error",
                message="Date of Expiry must be after Date of Issue.",
            )
        )
    if not record.vehicle_classes:
        issues.append(
            ValidationIssue(
                field="vehicle_classes",
                severity="warning",
                message="Vehicle / Class of Licence is empty; verify if vehicle classes appear on the back page.",
            )
        )
    return issues


@router.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "model": settings.GEMINI_MODEL,
    }


@router.get("/samples", response_model=List[SampleInfo])
def list_samples() -> List[SampleInfo]:
    return SAMPLES_CATALOG


@router.post("/samples/{sample_id}/load", response_model=DocumentResponse)
def load_sample_document(
    sample_id: str,
    request: Request,
    x_gemini_api_key: Optional[str] = Header(default=None),
) -> DocumentResponse:
    rate_limiter.check(request.client.host if request.client else "local")
    validate_safe_id(sample_id, "sample_id")
    sample = next((s for s in SAMPLES_CATALOG if s.id == sample_id), None)
    if sample is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sample document not found.")

    sample_path = settings.SAMPLES_DIR / sample.filename
    if not sample_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sample file missing on disk.")

    content = sample_path.read_bytes()
    return _ingest_and_extract(
        filename=sample.filename,
        mime_type=sample.mime_type,
        content=content,
        api_key=_resolve_api_key(x_gemini_api_key),
    )


@router.post("/documents/upload", response_model=DocumentResponse)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    x_gemini_api_key: Optional[str] = Header(default=None),
) -> DocumentResponse:
    rate_limiter.check(request.client.host if request.client else "local")
    content = await file.read()
    safe_name, detected_mime = validate_uploaded_file(file.filename, content)

    return _ingest_and_extract(
        filename=safe_name,
        mime_type=detected_mime,
        content=content,
        api_key=_resolve_api_key(x_gemini_api_key),
    )


@router.get("/documents/{doc_id}", response_model=DocumentResponse)
def get_document_details(doc_id: str) -> DocumentResponse:
    validate_safe_id(doc_id, "document_id")
    row = db.get_document(doc_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    pages = [PageContent.model_validate(p) for p in json.loads(row["pages_json"])]
    extraction = DrivingLicenceExtraction.model_validate_json(row["extraction_json"])
    saved_record = (
        FormRecordPayload.model_validate_json(row["saved_record_json"])
        if row["saved_record_json"]
        else None
    )
    edited_fields = json.loads(row["edited_fields_json"] or "[]")

    return DocumentResponse(
        document_id=row["id"],
        filename=row["filename"],
        mime_type=row["mime_type"],
        file_size=row["file_size"],
        page_count=row["page_count"],
        extraction_provider=row["extraction_provider"],
        created_at=row["created_at"],
        pages=pages,
        extraction=extraction,
        saved_record=saved_record,
        saved_at=row["saved_at"],
        edited_fields=edited_fields,
    )


@router.post("/documents/{doc_id}/re-extract", response_model=DocumentResponse)
def re_extract_document(
    doc_id: str,
    request: Request,
    x_gemini_api_key: Optional[str] = Header(default=None),
) -> DocumentResponse:
    rate_limiter.check(request.client.host if request.client else "local")
    validate_safe_id(doc_id, "document_id")
    row = db.get_document(doc_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    pages = [PageContent.model_validate(p) for p in json.loads(row["pages_json"])]
    api_key = _resolve_api_key(x_gemini_api_key)
    provider = "local-ocr"
    if api_key:
        try:
            extraction, pages = extract_with_gemini(doc_id=doc_id, pages=pages, api_key=api_key)
            provider = f"gemini:{settings.GEMINI_MODEL}"
        except Exception as exc:
            logger.warning("Gemini re-extraction failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Gemini extraction failed: {exc}",
            ) from exc
    else:
        extraction = extract_with_local_ocr(pages)

    chunks = build_document_chunks(pages, extraction)
    db.update_document_extraction(
        doc_id=doc_id,
        extraction=extraction,
        extraction_provider=provider,
        pages=pages,
        chunks=chunks,
    )
    return get_document_details(doc_id)


@router.get("/documents/{doc_id}/pages/{page_number}")
def get_document_page_image(doc_id: str, page_number: int) -> FileResponse:
    validate_safe_id(doc_id, "document_id")
    if page_number < 1 or page_number > settings.MAX_PDF_PAGES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid page number.")

    img_path = get_page_image_path(doc_id, page_number)
    if img_path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page image not found.")
    return FileResponse(path=str(img_path), media_type="image/png")


@router.post("/documents/{doc_id}/record", response_model=SaveFormResponse)
def save_document_record(doc_id: str, payload: FormRecordPayload) -> SaveFormResponse:
    validate_safe_id(doc_id, "document_id")
    row = db.get_document(doc_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    issues = validate_form_record(payload)
    blocking_errors = [i for i in issues if i.severity == "error"]
    if blocking_errors:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Form validation failed. Please fix the highlighted fields before saving.",
                "issues": [i.model_dump() for i in issues],
            },
        )

    extraction = DrivingLicenceExtraction.model_validate_json(row["extraction_json"])
    initial_map = {
        "full_name": extraction.full_name.value or "",
        "licence_number": extraction.licence_number.value or "",
        "date_of_birth": extraction.date_of_birth.value or "",
        "date_of_issue": extraction.date_of_issue.value or "",
        "date_of_expiry": extraction.date_of_expiry.value or "",
        "address": extraction.address.value or "",
        "vehicle_classes": extraction.vehicle_classes.value or "",
        "issuing_authority": extraction.issuing_authority.value or "",
        "notes": "",
    }
    edited_fields = [
        k for k, init_val in initial_map.items() if getattr(payload, k) != init_val.strip()
    ]

    saved_at = db.save_form_record(doc_id=doc_id, record=payload, edited_fields=edited_fields)
    return SaveFormResponse(
        document_id=doc_id,
        saved_at=saved_at,
        record=payload,
        edited_fields=edited_fields,
        validation_issues=issues,
    )


@router.get("/records", response_model=List[SavedRecordSummary])
def get_saved_records() -> List[SavedRecordSummary]:
    return db.list_saved_records()
