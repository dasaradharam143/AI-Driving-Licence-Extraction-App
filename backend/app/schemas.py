from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


ConfidenceLevel = Literal["high", "medium", "low"]


class ExtractedField(BaseModel):
    value: Optional[str] = Field(
        default=None,
        description="Extracted value from the document, or null if not present/illegible.",
    )
    confidence: ConfidenceLevel = Field(
        default="medium",
        description="Confidence in the extraction accuracy.",
    )
    source_page: Optional[int] = Field(
        default=None,
        description="1-based page number where this information was found.",
    )
    source_quote: Optional[str] = Field(
        default=None,
        description="Short verbatim snippet or field label + value from the document supporting this field.",
    )


class AdditionalDetail(BaseModel):
    label: str = Field(description="Field name, e.g., 'Blood Group', 'Restrictions', 'Organ Donor'.")
    value: str = Field(description="Extracted value for this field.")
    source_page: Optional[int] = Field(
        default=None,
        description="1-based page number where this detail was found.",
    )
    source_quote: Optional[str] = Field(
        default=None,
        description="Short verbatim snippet from the document.",
    )


class VehicleEntitlement(BaseModel):
    category: str = Field(description="Vehicle class/category code, e.g. 'B', 'LMV', 'MCWG', 'A'.")
    description: Optional[str] = Field(
        default=None,
        description="Description of vehicle class if stated on the document.",
    )
    valid_from: Optional[str] = Field(default=None, description="Start date for this category if listed.")
    valid_to: Optional[str] = Field(default=None, description="Expiry date for this category if listed.")
    restrictions: Optional[str] = Field(default=None, description="Any restriction code/note for this category.")
    source_page: Optional[int] = Field(default=None, description="1-based page number.")


class DrivingLicenceExtraction(BaseModel):
    full_name: ExtractedField = Field(default_factory=ExtractedField)
    licence_number: ExtractedField = Field(default_factory=ExtractedField)
    date_of_birth: ExtractedField = Field(default_factory=ExtractedField)
    date_of_issue: ExtractedField = Field(default_factory=ExtractedField)
    date_of_expiry: ExtractedField = Field(default_factory=ExtractedField)
    address: ExtractedField = Field(default_factory=ExtractedField)
    vehicle_classes: ExtractedField = Field(
        default_factory=ExtractedField,
        description="Comma-separated summary of all authorised vehicle classes/categories.",
    )
    issuing_authority: ExtractedField = Field(default_factory=ExtractedField)
    vehicle_entitlements: List[VehicleEntitlement] = Field(
        default_factory=list,
        description="Detailed breakdown of authorised vehicle categories if available.",
    )
    additional_details: List[AdditionalDetail] = Field(
        default_factory=list,
        description="Other relevant fields such as blood group, organ donor, restrictions, father/spouse name, country/state, discriminator.",
    )


class PageContent(BaseModel):
    page_number: int
    width: int
    height: int
    image_url: str
    ocr_text: str


class DocumentChunk(BaseModel):
    chunk_id: str
    page_number: int
    section: str
    text: str


class FormRecordPayload(BaseModel):
    full_name: str = Field(default="", max_length=200)
    licence_number: str = Field(default="", max_length=100)
    date_of_birth: str = Field(default="", max_length=60)
    date_of_issue: str = Field(default="", max_length=60)
    date_of_expiry: str = Field(default="", max_length=60)
    address: str = Field(default="", max_length=500)
    vehicle_classes: str = Field(default="", max_length=300)
    issuing_authority: str = Field(default="", max_length=200)
    additional_details: List[AdditionalDetail] = Field(default_factory=list)
    notes: str = Field(default="", max_length=1000)

    @field_validator(
        "full_name",
        "licence_number",
        "date_of_birth",
        "date_of_issue",
        "date_of_expiry",
        "address",
        "vehicle_classes",
        "issuing_authority",
        "notes",
        mode="before",
    )
    @classmethod
    def strip_text(cls, v: Optional[str]) -> str:
        return (v or "").strip()


class ValidationIssue(BaseModel):
    field: str
    severity: Literal["error", "warning"]
    message: str


class SaveFormResponse(BaseModel):
    document_id: str
    saved_at: str
    record: FormRecordPayload
    edited_fields: List[str]
    validation_issues: List[ValidationIssue]


class DocumentResponse(BaseModel):
    document_id: str
    filename: str
    mime_type: str
    file_size: int
    page_count: int
    extraction_provider: str
    created_at: str
    pages: List[PageContent]
    extraction: DrivingLicenceExtraction
    saved_record: Optional[FormRecordPayload] = None
    saved_at: Optional[str] = None
    edited_fields: List[str] = Field(default_factory=list)


class Citation(BaseModel):
    page_number: int = Field(description="1-based page number supporting the answer.")
    quote: str = Field(description="Exact verbatim text snippet from the document.")
    section: Optional[str] = Field(default=None, description="Section or chunk label.")


class AskQuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)

    @field_validator("question")
    @classmethod
    def clean_question(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty.")
        return cleaned


class AskQuestionResponse(BaseModel):
    answer: str = Field(description="Grounded answer based strictly on the document.")
    found_in_document: bool = Field(
        description="True if the requested information is present in the document; False if unavailable."
    )
    citations: List[Citation] = Field(
        default_factory=list,
        description="Page and quote citations from the uploaded document.",
    )
    provider: str = Field(default="gemini")
    retrieved_chunks: List[DocumentChunk] = Field(default_factory=list)


class ChatMessageRecord(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    found_in_document: Optional[bool] = None
    citations: List[Citation] = Field(default_factory=list)
    provider: Optional[str] = None
    created_at: str


class SampleInfo(BaseModel):
    id: str
    title: str
    description: str
    filename: str
    mime_type: str


class SavedRecordSummary(BaseModel):
    document_id: str
    filename: str
    full_name: str
    licence_number: str
    date_of_expiry: str
    saved_at: str
    edited_fields: List[str]
