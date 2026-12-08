from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, List, Tuple

from ..schemas import DocumentChunk, DrivingLicenceExtraction, PageContent

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> List[str]:
    return TOKEN_RE.findall(text.lower())


def build_document_chunks(
    pages: List[PageContent],
    extraction: DrivingLicenceExtraction | None = None,
) -> List[DocumentChunk]:
    """Split page OCR text and structured extraction into citable, page-indexed chunks."""
    chunks: List[DocumentChunk] = []

    for page in pages:
        raw_lines = [line.strip() for line in page.ocr_text.splitlines() if line.strip()]
        if not raw_lines:
            continue

        # Create overlapping line windows (6 lines per chunk, stride 4) plus full-page chunk
        if len(raw_lines) <= 8:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"p{page.page_number}_full",
                    page_number=page.page_number,
                    section=f"Page {page.page_number} OCR Text",
                    text="\n".join(raw_lines),
                )
            )
        else:
            window = 6
            stride = 4
            idx = 0
            part = 1
            while idx < len(raw_lines):
                segment = raw_lines[idx : idx + window]
                chunks.append(
                    DocumentChunk(
                        chunk_id=f"p{page.page_number}_s{part}",
                        page_number=page.page_number,
                        section=f"Page {page.page_number} · Lines {idx + 1}-{idx + len(segment)}",
                        text="\n".join(segment),
                    )
                )
                if idx + window >= len(raw_lines):
                    break
                idx += stride
                part += 1

    # Add structured field chunks anchored to their source page for high-precision lookup
    if extraction is not None:
        field_entries: List[Tuple[str, str, int | None, str | None]] = [
            ("Full Name", extraction.full_name.value or "", extraction.full_name.source_page, extraction.full_name.source_quote),
            ("Driving Licence Number", extraction.licence_number.value or "", extraction.licence_number.source_page, extraction.licence_number.source_quote),
            ("Date of Birth", extraction.date_of_birth.value or "", extraction.date_of_birth.source_page, extraction.date_of_birth.source_quote),
            ("Date of Issue", extraction.date_of_issue.value or "", extraction.date_of_issue.source_page, extraction.date_of_issue.source_quote),
            ("Date of Expiry", extraction.date_of_expiry.value or "", extraction.date_of_expiry.source_page, extraction.date_of_expiry.source_quote),
            ("Address", extraction.address.value or "", extraction.address.source_page, extraction.address.source_quote),
            ("Vehicle / Class of Licence", extraction.vehicle_classes.value or "", extraction.vehicle_classes.source_page, extraction.vehicle_classes.source_quote),
            ("Issuing Authority", extraction.issuing_authority.value or "", extraction.issuing_authority.source_page, extraction.issuing_authority.source_quote),
        ]
        for idx, (label, val, page_num, quote) in enumerate(field_entries):
            if val:
                page = page_num or 1
                text = f"{label}: {val}"
                if quote and quote != val:
                    text += f" (Source text: {quote})"
                chunks.append(
                    DocumentChunk(
                        chunk_id=f"ext_field_{idx}",
                        page_number=page,
                        section=f"Extracted · {label}",
                        text=text,
                    )
                )

        for idx, ent in enumerate(extraction.vehicle_entitlements):
            parts = [f"Vehicle Category {ent.category}"]
            if ent.description:
                parts.append(ent.description)
            if ent.valid_from or ent.valid_to:
                parts.append(f"Valid: {ent.valid_from or '?'} to {ent.valid_to or '?'}")
            if ent.restrictions:
                parts.append(f"Restrictions/Codes: {ent.restrictions}")
            chunks.append(
                DocumentChunk(
                    chunk_id=f"ext_ent_{idx}",
                    page_number=ent.source_page or 1,
                    section=f"Vehicle Entitlement · {ent.category}",
                    text=" | ".join(parts),
                )
            )

        for idx, detail in enumerate(extraction.additional_details):
            text = f"{detail.label}: {detail.value}"
            if detail.source_quote:
                text += f" (Source text: {detail.source_quote})"
            chunks.append(
                DocumentChunk(
                    chunk_id=f"ext_extra_{idx}",
                    page_number=detail.source_page or 1,
                    section=f"Additional · {detail.label}",
                    text=text,
                )
            )

    return chunks


# Domain synonym expansion to improve lexical recall on driving licence queries
SYNONYMS: Dict[str, List[str]] = {
    "drive": ["vehicle", "vehicles", "class", "classes", "category", "categories", "entitlement", "lmv", "mcwg", "car", "motorcycle"],
    "vehicle": ["vehicles", "class", "classes", "category", "categories", "entitlement", "authorised", "authorized"],
    "authorised": ["authorized", "entitlement", "category", "class", "vehicle"],
    "authorized": ["authorised", "entitlement", "category", "class", "vehicle"],
    "expire": ["expiry", "expiration", "valid", "till", "until", "4b"],
    "expiry": ["expire", "expiration", "valid", "till", "until", "4b"],
    "number": ["no", "licence", "license", "dl", "id", "5"],
    "birth": ["dob", "born", "3"],
    "issue": ["issued", "valid", "from", "4a"],
    "authority": ["issuing", "rto", "dvla", "dmv", "department", "4c"],
    "restriction": ["restrictions", "code", "codes", "condition", "conditions", "endorsement", "12"],
    "address": ["residence", "street", "road", "city", "postcode", "pin", "8"],
    "name": ["holder", "surname", "given", "1", "2"],
    "donor": ["organ"],
    "blood": ["group"],
}


def retrieve_top_chunks(
    query: str,
    chunks: List[DocumentChunk],
    top_k: int = 6,
) -> List[DocumentChunk]:
    """BM25-inspired retrieval with driving-licence query expansion."""
    if not chunks:
        return []

    raw_tokens = tokenize(query)
    expanded_tokens = list(raw_tokens)
    for t in raw_tokens:
        expanded_tokens.extend(SYNONYMS.get(t, []))

    query_counts = Counter(expanded_tokens)
    doc_tokens_list = [tokenize(f"{c.section} {c.text}") for c in chunks]
    num_docs = len(chunks)
    avg_len = sum(len(dt) for dt in doc_tokens_list) / max(num_docs, 1)

    df: Counter[str] = Counter()
    for dt in doc_tokens_list:
        df.update(set(dt))

    k1 = 1.5
    b = 0.75
    scored: List[Tuple[float, int, DocumentChunk]] = []

    for idx, (chunk, dt) in enumerate(zip(chunks, doc_tokens_list)):
        tf = Counter(dt)
        doc_len = max(len(dt), 1)
        score = 0.0
        for term, q_weight in query_counts.items():
            if term not in tf:
                continue
            idf = math.log(1.0 + (num_docs - df[term] + 0.5) / (df[term] + 0.5))
            freq = tf[term]
            denom = freq + k1 * (1.0 - b + b * (doc_len / max(avg_len, 1.0)))
            boost = 1.3 if term in raw_tokens else 0.7
            score += idf * ((freq * (k1 + 1.0)) / denom) * boost * min(q_weight, 2)

        # Slightly prefer OCR chunks as raw primary evidence alongside extracted summaries
        if score > 0 and chunk.chunk_id.startswith("p"):
            score *= 1.05
        scored.append((score, idx, chunk))

    scored.sort(key=lambda item: (-item[0], item[1]))
    top = [item[2] for item in scored[:top_k] if item[0] > 0]

    # Always include at least one full-page chunk from each page if nothing matched well
    if not top:
        seen_pages = set()
        for chunk in chunks:
            if chunk.page_number not in seen_pages:
                top.append(chunk)
                seen_pages.add(chunk.page_number)
            if len(top) >= top_k:
                break

    return top
