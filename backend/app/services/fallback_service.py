from __future__ import annotations

import re
from typing import List, Optional, Tuple

from ..schemas import (
    AdditionalDetail,
    AskQuestionResponse,
    Citation,
    DocumentChunk,
    DrivingLicenceExtraction,
    ExtractedField,
    FormRecordPayload,
    PageContent,
    VehicleEntitlement,
)
from .rag_service import retrieve_top_chunks, tokenize


def _search_pages(
    pages: List[PageContent],
    patterns: List[str],
) -> Tuple[Optional[str], Optional[int], Optional[str]]:
    for page in pages:
        lines = [ln.strip() for ln in page.ocr_text.splitlines() if ln.strip()]
        full_text = "\n".join(lines)
        for pat in patterns:
            match = re.search(pat, full_text, flags=re.IGNORECASE | re.MULTILINE)
            if match:
                val = match.group(1).strip(" :-|")
                quote = match.group(0).strip()
                if val:
                    return val, page.page_number, quote
    return None, None, None


def _make_field(
    val: Optional[str],
    page: Optional[int],
    quote: Optional[str],
    confidence: str = "medium",
) -> ExtractedField:
    if not val:
        return ExtractedField(value=None, confidence="low", source_page=None, source_quote=None)
    return ExtractedField(
        value=val,
        confidence=confidence,  # type: ignore[arg-type]
        source_page=page,
        source_quote=quote,
    )


def extract_with_local_ocr(pages: List[PageContent]) -> DrivingLicenceExtraction:
    """Deterministic local OCR parser fallback when Gemini API key is not configured."""
    # Name: check UK numbered fields (1. Surname / 2. Given Names) or generic Name:
    surname, p_sur, q_sur = _search_pages(pages, [r"(?:1\.?\s*Surname|Surname)\s*[:\-]?\s*([A-Z][A-Za-z' -]{1,40})"])
    given, p_giv, q_giv = _search_pages(pages, [r"(?:2\.?\s*Given\s*Names?|Given\s*Names?)\s*[:\-]?\s*([A-Z][A-Za-z' -]{1,50})"])
    if surname and given:
        full_name = f"{given} {surname}".strip()
        name_field = _make_field(full_name, p_sur or p_giv, f"{q_giv or ''} / {q_sur or ''}".strip(" /"), "high")
    else:
        name_val, p_name, q_name = _search_pages(
            pages,
            [
                r"(?:Full\s*Name|Holder\s*Name|Name)\s*[:\-]\s*([A-Z][A-Za-z.' -]{2,60})",
                r"^(?:Name)\s+([A-Z][A-Z .'-]{2,50})$",
            ],
        )
        name_field = _make_field(name_val, p_name, q_name, "medium")

    # Licence Number
    lic_val, p_lic, q_lic = _search_pages(
        pages,
        [
            r"(?:5\.?\s*(?:Driving\s*)?Licen[cs]e\s*(?:No\.?|Number)|DL\s*No\.?|Licen[cs]e\s*No\.?)\s*[:\-]?\s*([A-Z0-9][A-Z0-9 -]{5,24})",
            r"\b([A-Z]{2}\d{2}\s?\d{11})\b",
            r"\b([A-Z]{5}\d{6}[A-Z0-9]{5})\b",
        ],
    )
    lic_field = _make_field(lic_val, p_lic, q_lic, "high" if lic_val else "low")

    # Date of Birth
    dob_val, p_dob, q_dob = _search_pages(
        pages,
        [
            r"(?:3\.?\s*Date\s*of\s*Birth|Date\s*of\s*Birth|DOB)\s*[:\-]?\s*(\d{2}[/-]\d{2}[/-]\d{4}|\d{4}[/-]\d{2}[/-]\d{2})",
        ],
    )
    dob_field = _make_field(dob_val, p_dob, q_dob, "high" if dob_val else "low")

    # Date of Issue
    issue_val, p_iss, q_iss = _search_pages(
        pages,
        [
            r"(?:4a\.?\s*Date\s*of\s*Issue|Date\s*of\s*Issue|Issued(?:\s*On)?|DOI)\s*[:\-]?\s*(\d{2}[/-]\d{2}[/-]\d{4}|\d{4}[/-]\d{2}[/-]\d{2})",
        ],
    )
    issue_field = _make_field(issue_val, p_iss, q_iss, "high" if issue_val else "low")

    # Date of Expiry
    exp_val, p_exp, q_exp = _search_pages(
        pages,
        [
            r"(?:4b\.?\s*Date\s*of\s*Expiry|Date\s*of\s*Expiry|Valid\s*Till(?:\s*\(NT\))?|Valid\s*Until|Expiry\s*Date|EXP)\s*[:\-]?\s*(\d{2}[/-]\d{2}[/-]\d{4}|\d{4}[/-]\d{2}[/-]\d{2})",
        ],
    )
    exp_field = _make_field(exp_val, p_exp, q_exp, "high" if exp_val else "low")

    # Address
    addr_val, p_addr, q_addr = _search_pages(
        pages,
        [
            r"(?:8\.?\s*Address|Address|Permanent\s*Address)\s*[:\-]?\s*([^\n]{8,140})",
        ],
    )
    addr_field = _make_field(addr_val, p_addr, q_addr, "medium")

    # Vehicle Classes
    cls_val, p_cls, q_cls = _search_pages(
        pages,
        [
            r"(?:9\.?\s*Categories|Class\s*of\s*Vehicle(?:s)?|Vehicle\s*Class(?:es)?|Categories)\s*[:\-]?\s*([A-Z0-9/, &+-]{1,60})",
        ],
    )
    cls_field = _make_field(cls_val, p_cls, q_cls, "medium")

    # Issuing Authority
    auth_val, p_auth, q_auth = _search_pages(
        pages,
        [
            r"(?:4c\.?\s*Issuing\s*Authority|Issuing\s*Authority|Issued\s*By)\s*[:\-]?\s*([^\n]{3,80})",
        ],
    )
    auth_field = _make_field(auth_val, p_auth, q_auth, "medium")

    # Entitlements table lines (Page 2 or inline)
    entitlements: List[VehicleEntitlement] = []
    # Check for structured rows across pages (e.g., Category, Description, ValidFrom, ValidTo, Code)
    row_pattern = re.compile(
        r"^(AM|A1|A2|A|B1|B|BE|C1|C|D1|D|MCWG|LMV|HMV|TRANS)\s*\n?"
        r"([A-Za-z][^\n]{3,60})\s*\n?"
        r"(\d{2}[/-]\d{2}[/-]\d{4})\s*\n?"
        r"(\d{2}[/-]\d{2}[/-]\d{4})\s*\n?"
        r"([A-Za-z0-9(),-]+)$",
        flags=re.MULTILINE,
    )
    for page in pages:
        for m in row_pattern.finditer(page.ocr_text):
            code = m.group(5).strip()
            entitlements.append(
                VehicleEntitlement(
                    category=m.group(1).strip(),
                    description=m.group(2).strip(),
                    valid_from=m.group(3).strip(),
                    valid_to=m.group(4).strip(),
                    restrictions=None if code == "-" else code,
                    source_page=page.page_number,
                )
            )
    if not entitlements and cls_val:
        for cat in [c.strip() for c in re.split(r"[,/]+", cls_val) if c.strip()]:
            entitlements.append(VehicleEntitlement(category=cat, source_page=p_cls or 1))

    # Additional details
    additional: List[AdditionalDetail] = []
    extra_patterns = [
        ("Father / Guardian Name", r"(?:S/D/W\s*of|Son/Daughter/Wife\s*of|Father(?:'s)?\s*Name)\s*[:\-]?\s*([A-Za-z .'-]{2,60})"),
        ("Blood Group", r"(?:Blood\s*Group|\bBG\b)\s*[:\-]?\s*([ABO]{1,2}[+-])"),
        ("Organ Donor", r"(?:Organ\s*Donor)\s*[:\-]?\s*(YES|NO|Y|N)"),
        ("Restrictions / Codes", r"(?:12\.?\s*Information\s*Codes\s*/\s*Restrictions|Restrictions|Endorsements)\s*[:\-]?\s*([^\n]{2,140})"),
        ("Document Discriminator", r"(?:Document\s*Discriminator|\bDD\b)\s*[:\-]?\s*([A-Z0-9-]{4,40})"),
    ]
    for label, pat in extra_patterns:
        val, pg, qt = _search_pages(pages, [pat])
        if val:
            additional.append(AdditionalDetail(label=label, value=val, source_page=pg, source_quote=qt))

    return DrivingLicenceExtraction(
        full_name=name_field,
        licence_number=lic_field,
        date_of_birth=dob_field,
        date_of_issue=issue_field,
        date_of_expiry=exp_field,
        address=addr_field,
        vehicle_classes=cls_field,
        issuing_authority=auth_field,
        vehicle_entitlements=entitlements,
        additional_details=additional,
    )


def answer_with_local_rag(
    *,
    question: str,
    chunks: List[DocumentChunk],
    extraction: DrivingLicenceExtraction,
    saved_record: Optional[FormRecordPayload] = None,
) -> AskQuestionResponse:
    """Strictly grounded fallback Q&A using BM25 chunks + extracted fields (no hallucination)."""
    q_lower = question.lower()
    top_chunks = retrieve_top_chunks(question, chunks, top_k=5)

    # Check if question maps cleanly to a known extracted field
    unrelated_nouns = {
        "passport", "email", "mail", "phone", "mobile", "telephone", "ssn",
        "social", "pan", "aadhaar", "aadhar", "tax", "bank", "account",
        "credit", "salary", "income", "employer", "height", "weight",
        "eye", "eyes", "hair", "plate", "vin", "insurance", "policy",
    }
    q_words = set(tokenize(question))
    if q_words & unrelated_nouns:
        # Only answer if that specific attribute actually exists in OCR/additional details
        has_explicit = any((q_words & unrelated_nouns) & set(tokenize(c.text)) for c in chunks)
        if not has_explicit:
            return AskQuestionResponse(
                answer="That information is not available in the uploaded driving licence document.",
                found_in_document=False,
                citations=[],
                provider="local-ocr-rag",
                retrieved_chunks=top_chunks,
            )

    direct_checks = [
        (["expiry", "expire", "expiration", "valid till", "valid until"], "Date of Expiry", extraction.date_of_expiry, saved_record.date_of_expiry if saved_record else None),
        (["issue", "issued"], "Date of Issue", extraction.date_of_issue, saved_record.date_of_issue if saved_record else None),
        (["birth", "dob", "born", "age"], "Date of Birth", extraction.date_of_birth, saved_record.date_of_birth if saved_record else None),
        (["licence number", "license number", "dl number", "dl no", "licence no", "license no"], "Driving Licence Number", extraction.licence_number, saved_record.licence_number if saved_record else None),
        (["full name", "holder name", "holder's name", "name on", "who is"], "Full Name", extraction.full_name, saved_record.full_name if saved_record else None),
        (["address", "live", "residence"], "Address", extraction.address, saved_record.address if saved_record else None),
        (["authority", "rto", "dvla", "issued by"], "Issuing Authority", extraction.issuing_authority, saved_record.issuing_authority if saved_record else None),
    ]

    if any(k in q_lower for k in ["vehicle", "drive", "class", "category", "categories", "entitlement", "authorised", "authorized"]):
        classes_val = (saved_record.vehicle_classes if saved_record and saved_record.vehicle_classes else None) or extraction.vehicle_classes.value
        if classes_val or extraction.vehicle_entitlements:
            parts = []
            if classes_val:
                parts.append(f"Authorised vehicle classes: {classes_val}.")
            if extraction.vehicle_entitlements:
                details = "; ".join(
                    f"{e.category}"
                    + (f" ({e.description})" if e.description else "")
                    + (f" [valid {e.valid_from or '?'} to {e.valid_to or '?'}]" if (e.valid_from or e.valid_to) else "")
                    + (f" [restrictions: {e.restrictions}]" if e.restrictions else "")
                    for e in extraction.vehicle_entitlements
                )
                parts.append(f"Entitlements: {details}")
            cites: List[Citation] = []
            if extraction.vehicle_classes.source_page and extraction.vehicle_classes.source_quote:
                cites.append(
                    Citation(
                        page_number=extraction.vehicle_classes.source_page,
                        quote=extraction.vehicle_classes.source_quote,
                        section="Vehicle / Class of Licence",
                    )
                )
            for c in top_chunks[:2]:
                if not any(existing.page_number == c.page_number and existing.quote == c.text[:180] for existing in cites):
                    cites.append(Citation(page_number=c.page_number, quote=c.text[:180], section=c.section))
            return AskQuestionResponse(
                answer=" ".join(parts),
                found_in_document=True,
                citations=cites,
                provider="local-ocr-rag",
                retrieved_chunks=top_chunks,
            )

    for keywords, label, field, edited_val in direct_checks:
        if any(k in q_lower for k in keywords):
            val = edited_val or field.value
            if val:
                cites = []
                if field.source_page or field.source_quote:
                    cites.append(
                        Citation(
                            page_number=field.source_page or 1,
                            quote=field.source_quote or f"{label}: {val}",
                            section=label,
                        )
                    )
                return AskQuestionResponse(
                    answer=f"According to the document, the {label.lower()} is **{val}**.",
                    found_in_document=True,
                    citations=cites,
                    provider="local-ocr-rag",
                    retrieved_chunks=top_chunks,
                )

    # Check additional details & top chunks overlap
    q_tokens = set(tokenize(question))
    for detail in extraction.additional_details:
        d_tokens = set(tokenize(f"{detail.label} {detail.value}"))
        if q_tokens & d_tokens:
            return AskQuestionResponse(
                answer=f"From the document ({detail.label}): **{detail.value}**.",
                found_in_document=True,
                citations=[
                    Citation(
                        page_number=detail.source_page or 1,
                        quote=detail.source_quote or f"{detail.label}: {detail.value}",
                        section=detail.label,
                    )
                ],
                provider="local-ocr-rag",
                retrieved_chunks=top_chunks,
            )

    # Check raw chunk token overlap (excluding stopwords)
    stopwords = {
        "what", "is", "the", "are", "this", "person", "on", "in", "of", "to",
        "a", "an", "for", "and", "or", "does", "have", "any", "there", "listed",
        "document", "licence", "license", "holder", "s", "number", "date",
    }
    meaningful_q = q_tokens - stopwords
    matched_chunks = [
        c for c in top_chunks
        if meaningful_q and len(meaningful_q & set(tokenize(c.text))) >= max(1, (len(meaningful_q) + 1) // 2)
    ]
    if matched_chunks:
        best = matched_chunks[0]
        return AskQuestionResponse(
            answer=f"Based on Page {best.page_number} ({best.section}):\n{best.text}",
            found_in_document=True,
            citations=[Citation(page_number=best.page_number, quote=best.text[:220], section=best.section)],
            provider="local-ocr-rag",
            retrieved_chunks=top_chunks,
        )

    return AskQuestionResponse(
        answer="That information is not available in the uploaded driving licence document.",
        found_in_document=False,
        citations=[],
        provider="local-ocr-rag",
        retrieved_chunks=top_chunks,
    )
