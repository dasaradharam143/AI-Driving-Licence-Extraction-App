from __future__ import annotations

import json
import logging
from typing import List, Optional

from fastapi import APIRouter, Header, HTTPException, Request, status

from .. import db
from ..config import settings
from ..schemas import (
    AskQuestionRequest,
    AskQuestionResponse,
    ChatMessageRecord,
    DocumentChunk,
    DrivingLicenceExtraction,
    FormRecordPayload,
    PageContent,
)
from ..security import rate_limiter, validate_safe_id
from ..services.fallback_service import answer_with_local_rag
from ..services.gemini_service import answer_with_gemini

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["chat"])


@router.get("/{doc_id}/chat", response_model=List[ChatMessageRecord])
def get_document_chat(doc_id: str) -> List[ChatMessageRecord]:
    validate_safe_id(doc_id, "document_id")
    if db.get_document(doc_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return db.get_chat_history(doc_id)


@router.post("/{doc_id}/ask", response_model=AskQuestionResponse)
def ask_document(
    doc_id: str,
    payload: AskQuestionRequest,
    request: Request,
    x_gemini_api_key: Optional[str] = Header(default=None),
) -> AskQuestionResponse:
    rate_limiter.check(request.client.host if request.client else "local")
    validate_safe_id(doc_id, "document_id")

    row = db.get_document(doc_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    pages = [PageContent.model_validate(p) for p in json.loads(row["pages_json"])]
    chunks = [DocumentChunk.model_validate(c) for c in json.loads(row["chunks_json"])]
    extraction = DrivingLicenceExtraction.model_validate_json(row["extraction_json"])
    saved_record = (
        FormRecordPayload.model_validate_json(row["saved_record_json"])
        if row["saved_record_json"]
        else None
    )

    api_key = (x_gemini_api_key or "").strip() or settings.GEMINI_API_KEY

    if api_key:
        try:
            response = answer_with_gemini(
                doc_id=doc_id,
                question=payload.question,
                pages=pages,
                chunks=chunks,
                extraction=extraction,
                saved_record=saved_record,
                api_key=api_key,
            )
        except Exception as exc:
            logger.warning("Gemini Q&A failed, falling back to local grounded RAG: %s", exc)
            response = answer_with_local_rag(
                question=payload.question,
                chunks=chunks,
                extraction=extraction,
                saved_record=saved_record,
            )
            response.provider = "local-ocr-rag (gemini-fallback)"
    else:
        response = answer_with_local_rag(
            question=payload.question,
            chunks=chunks,
            extraction=extraction,
            saved_record=saved_record,
        )

    db.append_chat_message(doc_id=doc_id, role="user", content=payload.question)
    db.append_chat_message(
        doc_id=doc_id,
        role="assistant",
        content=response.answer,
        found_in_document=response.found_in_document,
        citations=response.citations,
        provider=response.provider,
    )

    return response
