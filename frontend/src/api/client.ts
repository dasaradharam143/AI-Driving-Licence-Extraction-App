import type {
  AskQuestionResponse,
  ChatMessageRecord,
  DocumentResponse,
  FormRecordPayload,
  HealthStatus,
  SampleInfo,
  SavedRecordSummary,
  SaveFormResponse,
  ValidationIssue,
} from "../types";

export class ApiError extends Error {
  status: number;
  issues?: ValidationIssue[];

  constructor(message: string, status: number, issues?: ValidationIssue[]) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.issues = issues;
  }
}

function buildHeaders(apiKey?: string, json = false): HeadersInit {
  const headers: Record<string, string> = {};
  if (json) {
    headers["Content-Type"] = "application/json";
  }
  if (apiKey && apiKey.trim()) {
    headers["X-Gemini-Api-Key"] = apiKey.trim();
  }
  return headers;
}

async function apiFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init);
  } catch (err) {
    if (err instanceof TypeError) {
      throw new ApiError(
        "Unable to connect to the backend API server. Please ensure the FastAPI server is running on port 8000.",
        0,
      );
    }
    throw err;
  }
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (res.ok) {
    return (await res.json()) as T;
  }
  let message = `Request failed (${res.status})`;
  let issues: ValidationIssue[] | undefined;
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") {
      message = body.detail;
    } else if (body?.detail && typeof body.detail === "object") {
      message = body.detail.message || message;
      issues = body.detail.issues;
    }
  } catch {
    // ignore non-JSON error body
  }
  throw new ApiError(message, res.status, issues);
}

export async function getHealth(): Promise<HealthStatus> {
  const res = await apiFetch("/api/health");
  return handleResponse<HealthStatus>(res);
}

export async function listSamples(): Promise<SampleInfo[]> {
  const res = await apiFetch("/api/samples");
  return handleResponse<SampleInfo[]>(res);
}

export async function loadSample(sampleId: string, apiKey?: string): Promise<DocumentResponse> {
  const res = await apiFetch(`/api/samples/${encodeURIComponent(sampleId)}/load`, {
    method: "POST",
    headers: buildHeaders(apiKey),
  });
  return handleResponse<DocumentResponse>(res);
}

export async function uploadDocument(file: File, apiKey?: string): Promise<DocumentResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await apiFetch("/api/documents/upload", {
    method: "POST",
    headers: buildHeaders(apiKey),
    body: form,
  });
  return handleResponse<DocumentResponse>(res);
}

export async function getDocument(docId: string): Promise<DocumentResponse> {
  const res = await apiFetch(`/api/documents/${encodeURIComponent(docId)}`);
  return handleResponse<DocumentResponse>(res);
}

export async function reExtractDocument(docId: string, apiKey?: string): Promise<DocumentResponse> {
  const res = await apiFetch(`/api/documents/${encodeURIComponent(docId)}/re-extract`, {
    method: "POST",
    headers: buildHeaders(apiKey),
  });
  return handleResponse<DocumentResponse>(res);
}

export async function saveFormRecord(
  docId: string,
  payload: FormRecordPayload,
): Promise<SaveFormResponse> {
  const res = await apiFetch(`/api/documents/${encodeURIComponent(docId)}/record`, {
    method: "POST",
    headers: buildHeaders(undefined, true),
    body: JSON.stringify(payload),
  });
  return handleResponse<SaveFormResponse>(res);
}

export async function listSavedRecords(): Promise<SavedRecordSummary[]> {
  const res = await apiFetch("/api/records");
  return handleResponse<SavedRecordSummary[]>(res);
}

export async function getChatHistory(docId: string): Promise<ChatMessageRecord[]> {
  const res = await apiFetch(`/api/documents/${encodeURIComponent(docId)}/chat`);
  return handleResponse<ChatMessageRecord[]>(res);
}

export async function askDocument(
  docId: string,
  question: string,
  apiKey?: string,
): Promise<AskQuestionResponse> {
  const res = await apiFetch(`/api/documents/${encodeURIComponent(docId)}/ask`, {
    method: "POST",
    headers: buildHeaders(apiKey, true),
    body: JSON.stringify({ question }),
  });
  return handleResponse<AskQuestionResponse>(res);
}
