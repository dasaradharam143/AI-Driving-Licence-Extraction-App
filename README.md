# LicenceLens AI — Driving Licence Extraction & Grounded Document Q&A

An AI-powered full-stack web application that reads driving licence documents (multi-page PDFs and scanned card images), extracts structured fields with page/source citations, auto-populates an editable and validated review form, persists verified records, and enables strictly grounded Q&A against the uploaded document.

---

## 1. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript 5, Vite 5, Lucide Icons, custom CSS |
| **Backend API** | Python 3.9+, FastAPI, Uvicorn, Pydantic v2, `python-multipart` |
| **Document & OCR Processing** | PyMuPDF (`fitz`), Pillow (`PIL` with EXIF orientation normalization), RapidOCR (`rapidocr-onnxruntime`) |
| **AI / LLM & RAG** | Google Gemini API (`google-genai`, `gemini-3.8-flash`), Pydantic JSON Schema Structured Outputs, page-indexed BM25 retrieval with domain synonym expansion |
| **Storage** | SQLite (WAL mode) for document metadata, OCR/RAG chunks, verified records, and chat history; UUID-keyed local file storage |
| **Testing** | Pytest, FastAPI `TestClient` (`httpx`), TypeScript compiler (`tsc --noEmit` via `npm run build`) |

---

## 2. Architecture

```text
┌──────────────────────────────────────────────────────────────────────┐
│                     React + TypeScript SPA (Vite)                    │
│  UploadPanel  │  DocumentViewer  │  LicenceForm  │  AskDocumentChat  │
└──────────────────────────┬───────────────────────────────────────────┘
                           │ REST API (/api/*) + Security Headers
┌──────────────────────────▼───────────────────────────────────────────┐
│                         FastAPI Backend                              │
│  - security.py: Magic-byte MIME validation, size limits, rate limit  │
│  - routers/documents.py: Upload, sample loading, page PNGs, save     │
│  - routers/chat.py: Grounded Ask-the-Document Q&A & chat history     │
└──────┬─────────────────────────────┬──────────────────────────┬──────┘
       │                             │                          │
┌──────▼──────────────┐   ┌──────────▼───────────┐   ┌──────────▼──────┐
│ document_processor  │   │ gemini_service.py    │   │ rag_service.py  │
│ - PyMuPDF PDF->PNG  │   │ - Multimodal Vision  │   │ - Page chunks   │
│ - Pillow EXIF norm  │   │ - Structured JSON    │   │ - BM25 + domain │
│ - RapidOCR text     │   │ - Fallback:          │   │   synonym index │
└─────────────────────┘   │   fallback_service.py│   └─────────────────┘
                          └──────────┬───────────┘
                                     │
                          ┌──────────▼───────────┐
                          │   SQLite (data/app.db)│
                          └──────────────────────┘
```

### Request Flow
1. **Ingestion (`POST /api/documents/upload` or `/api/samples/{id}/load`)**: Validates file extension + magic-byte signature (`PDF`, `PNG`, `JPG/JPEG`, `WEBP`, max `10 MB`), stores bytes under a sanitized UUID filename, renders each page (`<= 10` pages) to PNG at ~160 DPI, and extracts PDF text layer / RapidOCR text per page.
2. **Extraction**: Extracts structured driving licence fields (`full_name`, `licence_number`, `date_of_birth`, `date_of_issue`, `date_of_expiry`, `address`, `vehicle_classes`, `issuing_authority`, `vehicle_entitlements`, and `additional_details`) with `confidence`, `source_page`, and `source_quote`.
3. **Review, Edit & Save (`POST /api/documents/{id}/record`)**: Auto-populates the frontend form with clickable source badges (`Page N · "..."`). Users can edit any field, add/remove custom details, validate chronological dates (`Date of Issue > Date of Birth`, `Date of Expiry > Date of Issue`), export JSON, and save to SQLite with edited-field tracking.
4. **Grounded Q&A (`POST /api/documents/{id}/ask`)**: Retrieves the top page-indexed chunks via BM25, attaches the corresponding document page images (when Gemini is enabled), and produces a grounded answer with clickable page/quote citations or an explicit `"not available"` refusal when the requested information is absent.

---

## 3. Setup & Run Instructions

### Prerequisites
- Python 3.9+ (`python --version`)
- Node.js 18+ and npm (`node -v`, `npm -v`)

### Option A: Single-Server Mode (FastAPI serves API + built React UI)
```powershell
cd driving-licence-ai

# 1. Create and activate Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

# 2. Configure environment (optional GEMINI_API_KEY)
copy .env.example .env

# 3. Generate synthetic test driving licence samples (if needed)
python scripts/generate_samples.py

# 4. Build the React frontend
cd frontend
npm install
npm run build
cd ..

# 5. Start the application server
$env:PYTHONPATH="backend"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open **http://127.0.0.1:8000** in your browser.

### Option B: Development Mode (Vite HMR + FastAPI reload)
- Terminal 1 (Backend on port `8000`):
  ```powershell
  cd driving-licence-ai
  .\.venv\Scripts\Activate.ps1
  $env:PYTHONPATH="backend"
  uvicorn app.main:app --reload --port 8000
  ```
- Terminal 2 (Frontend on port `5173`, proxying `/api` to `127.0.0.1:8000`):
  ```powershell
  cd driving-licence-ai\frontend
  npm run dev
  ```

### Running Tests
```powershell
cd driving-licence-ai
$env:PYTHONPATH="backend"
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 4. AI / LLM Approach

- **Multimodal Extraction (`gemini_service.py`)**:
  - Sends rendered page PNGs alongside any preliminary local OCR hints to **`gemini-3.8-flash`** using strict **Structured Output** constrained to the `GeminiExtractionEnvelope` Pydantic schema (`DrivingLicenceExtraction` + per-page verbatim transcriptions).
  - Supports both the modern `client.interactions.create(...)` API (`google-genai >= 2.0.0`) and `client.models.generate_content(...)` (`google-genai 1.x` on Python 3.9) automatically.
  - System instructions explicitly treat all text inside the uploaded document as **untrusted data**, mitigating prompt injection, and instruct the model to return `null` rather than guessing illegible/missing fields.
- **Grounded RAG Q&A (`rag_service.py` + `gemini_service.py`)**:
  - Builds page-anchored chunks from overlapping OCR line windows and extracted field/entitlement records.
  - Uses BM25 scoring with driving-licence domain synonym expansion (`drive -> vehicle, class, category, entitlement`, `expire -> expiry, valid, till, 4b`, etc.) to retrieve the most relevant chunks.
  - Passes retrieved chunks + relevant page images to Gemini under a strict grounding schema (`answer`, `found_in_document`, `citations`), returning `found_in_document: false` with empty citations if the answer is not present in the document.
- **Offline / No-Key Local OCR + RAG Fallback (`fallback_service.py`)**:
  - When `GEMINI_API_KEY` is omitted, the app uses `PyMuPDF` + `RapidOCR` + layout/regex extraction and deterministic BM25 RAG Q&A with explicit unrelated-entity detection (e.g. passport number, email, SSN) so there are zero hallucinations even offline.
  - Users can also paste a temporary Gemini API key in the UI's **API Key** modal (kept in memory only, never persisted to `localStorage`) without restarting the server.

---

## 5. Key Technical Decisions

1. **Dual-Engine Design (Gemini Multimodal + Local RapidOCR Fallback)**: Ensures evaluators can test the entire app immediately offline with zero external credentials while unlocking full multimodal vision accuracy when `GEMINI_API_KEY` is configured.
2. **Page-Rendered Document Viewer + Clickable Citations**: Rendering PDFs and EXIF-normalized images into per-page PNGs lets the UI display a reliable, zoomable, rotatable viewer and jump directly to `Page N` whenever a user clicks a field source pill or AI chat citation.
3. **Structured Schemas Over Free-Form Prompts**: Enforcing Pydantic JSON schemas on both extraction and Q&A guarantees predictable types, field-level confidence, and verifiable citations.
4. **Defense-in-Depth Upload & API Security**:
   - Magic-byte header verification matching the file extension (prevents spoofed `.png`/`.pdf` uploads).
   - Separate stem/extension sanitization and UUID filenames on disk (prevents path traversal and non-ASCII extension loss).
   - Strict CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, CORS allowlist, and in-memory IP sliding-window rate limiting.
5. **Single-Origin Deployment Option**: FastAPI serves the compiled `frontend/dist` bundle directly, simplifying local review and containerized deployment to one process on one port.

---

## 6. Known Limitations

- **Local Fallback vs. Gemini Vision**: Without `GEMINI_API_KEY`, the local `RapidOCR` + regex parser relies on common driving licence field labels (e.g., UK numbered fields `1.`, `2.`, `4a.`, `4b.`, `5.`, or labeled `Name:`, `DL No:`, `DOB:`) and may miss fields on heavily stylized, skewed, or unlabeled international cards compared to Gemini multimodal extraction.
- **Python 3.9 SDK Compatibility**: Python 3.9 resolves `google-genai==1.47.0` (`client.models.generate_content`), whereas `google-genai >= 2.25.0` (`client.interactions.create`) requires Python 3.10+. Both paths are implemented in `gemini_service.py`.
- **Single-Instance Persistence & Rate Limiting**: SQLite (local disk) and the in-memory rate limiter are tailored for single-instance/demo deployments; multi-worker production deployments would swap to PostgreSQL + Redis + object storage.
- **No Bounding-Box OCR Overlay**: Citations highlight the exact page and verbatim quoted snippet in a verification banner rather than drawing coordinate bounding boxes directly over the image canvas.
- **Synthetic Sample Fixtures**: The two included samples (`backend/samples/sample_uk_driving_licence.pdf` and `backend/samples/sample_india_dl_card.png`) are synthetically generated test fixtures created with `scripts/generate_samples.py`.

---

## 7. AI Development Tools Used

- **Antigravity AI Agent**: Used for architecture planning, backend/frontend code generation, automated test authoring, and browser-based end-to-end verification.
- **Gemini API Docs MCP (`gemini-api-docs`)**: Used to verify current `google-genai` SDK structured output, multimodal input, and `interactions` / `generate_content` API specifications.
- **Google Gemini (`gemini-3.8-flash` / `google-genai`)**: Integrated as the application's primary multimodal extraction and grounded Q&A engine.
