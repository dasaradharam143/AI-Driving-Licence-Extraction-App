from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

from .config import settings
from .schemas import (
    ChatMessageRecord,
    Citation,
    DocumentChunk,
    DrivingLicenceExtraction,
    FormRecordPayload,
    PageContent,
    SavedRecordSummary,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(settings.DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;
            PRAGMA foreign_keys=ON;

            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                storage_path TEXT NOT NULL,
                page_count INTEGER NOT NULL,
                extraction_provider TEXT NOT NULL,
                pages_json TEXT NOT NULL,
                chunks_json TEXT NOT NULL,
                extraction_json TEXT NOT NULL,
                saved_record_json TEXT,
                edited_fields_json TEXT,
                saved_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                found_in_document INTEGER,
                citations_json TEXT NOT NULL DEFAULT '[]',
                provider TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
            );
            """
        )


def save_document(
    *,
    doc_id: str,
    filename: str,
    mime_type: str,
    file_size: int,
    storage_path: str,
    pages: List[PageContent],
    chunks: List[DocumentChunk],
    extraction: DrivingLicenceExtraction,
    extraction_provider: str,
) -> str:
    created_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO documents (
                id, filename, mime_type, file_size, storage_path,
                page_count, extraction_provider, pages_json, chunks_json,
                extraction_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id,
                filename,
                mime_type,
                file_size,
                storage_path,
                len(pages),
                extraction_provider,
                json.dumps([p.model_dump() for p in pages]),
                json.dumps([c.model_dump() for c in chunks]),
                extraction.model_dump_json(),
                created_at,
            ),
        )
    return created_at


def update_document_extraction(
    *,
    doc_id: str,
    extraction: DrivingLicenceExtraction,
    extraction_provider: str,
    pages: Optional[List[PageContent]] = None,
    chunks: Optional[List[DocumentChunk]] = None,
) -> None:
    with get_conn() as conn:
        if pages is not None and chunks is not None:
            conn.execute(
                """
                UPDATE documents
                SET extraction_json = ?, extraction_provider = ?, pages_json = ?, chunks_json = ?
                WHERE id = ?
                """,
                (
                    extraction.model_dump_json(),
                    extraction_provider,
                    json.dumps([p.model_dump() for p in pages]),
                    json.dumps([c.model_dump() for c in chunks]),
                    doc_id,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE documents
                SET extraction_json = ?, extraction_provider = ?
                WHERE id = ?
                """,
                (extraction.model_dump_json(), extraction_provider, doc_id),
            )


def get_document(doc_id: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if row is None:
            return None
        return dict(row)


def save_form_record(
    *,
    doc_id: str,
    record: FormRecordPayload,
    edited_fields: List[str],
) -> str:
    saved_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE documents
            SET saved_record_json = ?, edited_fields_json = ?, saved_at = ?
            WHERE id = ?
            """,
            (
                record.model_dump_json(),
                json.dumps(edited_fields),
                saved_at,
                doc_id,
            ),
        )
    return saved_at


def list_saved_records() -> List[SavedRecordSummary]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, filename, saved_record_json, edited_fields_json, saved_at
            FROM documents
            WHERE saved_record_json IS NOT NULL
            ORDER BY saved_at DESC
            LIMIT 50
            """
        ).fetchall()
    results: List[SavedRecordSummary] = []
    for row in rows:
        record = FormRecordPayload.model_validate_json(row["saved_record_json"])
        edited = json.loads(row["edited_fields_json"] or "[]")
        results.append(
            SavedRecordSummary(
                document_id=row["id"],
                filename=row["filename"],
                full_name=record.full_name,
                licence_number=record.licence_number,
                date_of_expiry=record.date_of_expiry,
                saved_at=row["saved_at"],
                edited_fields=edited,
            )
        )
    return results


def append_chat_message(
    *,
    doc_id: str,
    role: str,
    content: str,
    found_in_document: Optional[bool] = None,
    citations: Optional[List[Citation]] = None,
    provider: Optional[str] = None,
) -> ChatMessageRecord:
    created_at = utc_now_iso()
    citations_json = json.dumps([c.model_dump() for c in (citations or [])])
    found_int = None if found_in_document is None else (1 if found_in_document else 0)
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO chat_messages (
                document_id, role, content, found_in_document, citations_json, provider, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (doc_id, role, content, found_int, citations_json, provider, created_at),
        )
        msg_id = cur.lastrowid
    return ChatMessageRecord(
        id=int(msg_id),
        role=role,  # type: ignore[arg-type]
        content=content,
        found_in_document=found_in_document,
        citations=citations or [],
        provider=provider,
        created_at=created_at,
    )


def get_chat_history(doc_id: str) -> List[ChatMessageRecord]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, role, content, found_in_document, citations_json, provider, created_at
            FROM chat_messages
            WHERE document_id = ?
            ORDER BY id ASC
            """,
            (doc_id,),
        ).fetchall()
    messages: List[ChatMessageRecord] = []
    for row in rows:
        raw_cites = json.loads(row["citations_json"] or "[]")
        cites = [Citation.model_validate(c) for c in raw_cites]
        found_val = None if row["found_in_document"] is None else bool(row["found_in_document"])
        messages.append(
            ChatMessageRecord(
                id=row["id"],
                role=row["role"],
                content=row["content"],
                found_in_document=found_val,
                citations=cites,
                provider=row["provider"],
                created_at=row["created_at"],
            )
        )
    return messages
