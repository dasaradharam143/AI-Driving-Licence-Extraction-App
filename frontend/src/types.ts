export type ConfidenceLevel = "high" | "medium" | "low";

export interface ExtractedField {
  value: string | null;
  confidence: ConfidenceLevel;
  source_page: number | null;
  source_quote: string | null;
}

export interface AdditionalDetail {
  label: string;
  value: string;
  source_page?: number | null;
  source_quote?: string | null;
}

export interface VehicleEntitlement {
  category: string;
  description?: string | null;
  valid_from?: string | null;
  valid_to?: string | null;
  restrictions?: string | null;
  source_page?: number | null;
}

export interface DrivingLicenceExtraction {
  full_name: ExtractedField;
  licence_number: ExtractedField;
  date_of_birth: ExtractedField;
  date_of_issue: ExtractedField;
  date_of_expiry: ExtractedField;
  address: ExtractedField;
  vehicle_classes: ExtractedField;
  issuing_authority: ExtractedField;
  vehicle_entitlements: VehicleEntitlement[];
  additional_details: AdditionalDetail[];
}

export interface PageContent {
  page_number: number;
  width: number;
  height: number;
  image_url: string;
  ocr_text: string;
}

export interface DocumentChunk {
  chunk_id: string;
  page_number: number;
  section: string;
  text: string;
}

export interface FormRecordPayload {
  full_name: string;
  licence_number: string;
  date_of_birth: string;
  date_of_issue: string;
  date_of_expiry: string;
  address: string;
  vehicle_classes: string;
  issuing_authority: string;
  additional_details: AdditionalDetail[];
  notes: string;
}

export interface ValidationIssue {
  field: string;
  severity: "error" | "warning";
  message: string;
}

export interface SaveFormResponse {
  document_id: string;
  saved_at: string;
  record: FormRecordPayload;
  edited_fields: string[];
  validation_issues: ValidationIssue[];
}

export interface DocumentResponse {
  document_id: string;
  filename: string;
  mime_type: string;
  file_size: number;
  page_count: number;
  extraction_provider: string;
  created_at: string;
  pages: PageContent[];
  extraction: DrivingLicenceExtraction;
  saved_record: FormRecordPayload | null;
  saved_at: string | null;
  edited_fields: string[];
}

export interface Citation {
  page_number: number;
  quote: string;
  section?: string | null;
}

export interface AskQuestionResponse {
  answer: string;
  found_in_document: boolean;
  citations: Citation[];
  provider: string;
  retrieved_chunks: DocumentChunk[];
}

export interface ChatMessageRecord {
  id: number;
  role: "user" | "assistant";
  content: string;
  found_in_document: boolean | null;
  citations: Citation[];
  provider: string | null;
  created_at: string;
  retrieved_chunks?: DocumentChunk[];
}

export interface SampleInfo {
  id: string;
  title: string;
  description: string;
  filename: string;
  mime_type: string;
}

export interface SavedRecordSummary {
  document_id: string;
  filename: string;
  full_name: string;
  licence_number: string;
  date_of_expiry: string;
  saved_at: string;
  edited_fields: string[];
}

export interface HealthStatus {
  status: string;
  app: string;
  gemini_configured: boolean;
  model: string;
}

export interface ActiveHighlight {
  pageNumber: number;
  quote: string;
  label?: string;
}
