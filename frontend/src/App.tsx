import React, { useEffect, useState } from "react";
import {
  Database,
  FilePlus2,
  KeyRound,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  ApiError,
  askDocument,
  getChatHistory,
  getDocument,
  getHealth,
  listSamples,
  listSavedRecords,
  loadSample,
  reExtractDocument,
  saveFormRecord,
  uploadDocument,
} from "./api/client";
import { AskDocumentChat } from "./components/AskDocumentChat";
import { DocumentViewer } from "./components/DocumentViewer";
import { LicenceForm } from "./components/LicenceForm";
import { SavedRecordsModal, SettingsModal } from "./components/Modals";
import { UploadPanel } from "./components/UploadPanel";
import type {
  ActiveHighlight,
  ChatMessageRecord,
  DocumentResponse,
  FormRecordPayload,
  HealthStatus,
  SampleInfo,
  SavedRecordSummary,
  ValidationIssue,
} from "./types";

export const App: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [samples, setSamples] = useState<SampleInfo[]>([]);
  const [sessionApiKey, setSessionApiKey] = useState("");
  const [doc, setDoc] = useState<DocumentResponse | null>(null);
  const [activePage, setActivePage] = useState(1);
  const [highlight, setHighlight] = useState<ActiveHighlight | null>(null);
  const [mobileTab, setMobileTab] = useState<"form" | "chat">("form");

  const [loadingDoc, setLoadingDoc] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [savingForm, setSavingForm] = useState(false);
  const [serverIssues, setServerIssues] = useState<ValidationIssue[]>([]);
  const [saveBanner, setSaveBanner] = useState<string | null>(null);

  const [messages, setMessages] = useState<ChatMessageRecord[]>([]);
  const [asking, setAsking] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  const [recordsOpen, setRecordsOpen] = useState(false);
  const [savedRecords, setSavedRecords] = useState<SavedRecordSummary[]>([]);
  const [settingsOpen, setSettingsOpen] = useState(false);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => {});
    listSamples().then(setSamples).catch(() => {});
  }, []);

  const activateDocument = async (loaded: DocumentResponse) => {
    setDoc(loaded);
    setActivePage(1);
    setHighlight(null);
    setServerIssues([]);
    setSaveBanner(
      loaded.saved_at
        ? `Previously saved at ${new Date(loaded.saved_at).toLocaleString()}`
        : null,
    );
    setChatError(null);
    try {
      const history = await getChatHistory(loaded.document_id);
      setMessages(history);
    } catch {
      setMessages([]);
    }
  };

  const handleUploadFile = async (file: File) => {
    setLoadingDoc(true);
    setUploadError(null);
    try {
      const res = await uploadDocument(file, sessionApiKey);
      await activateDocument(res);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Failed to process file.");
    } finally {
      setLoadingDoc(false);
    }
  };

  const handleLoadSample = async (sampleId: string) => {
    setLoadingDoc(true);
    setUploadError(null);
    try {
      const res = await loadSample(sampleId, sessionApiKey);
      await activateDocument(res);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Failed to load sample.");
    } finally {
      setLoadingDoc(false);
    }
  };

  const handleOpenSavedDoc = async (docId: string) => {
    setLoadingDoc(true);
    setUploadError(null);
    try {
      const res = await getDocument(docId);
      await activateDocument(res);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Failed to load saved document.");
    } finally {
      setLoadingDoc(false);
    }
  };

  const handleReExtract = async () => {
    if (!doc) return;
    setLoadingDoc(true);
    try {
      const updated = await reExtractDocument(doc.document_id, sessionApiKey);
      setDoc(updated);
      setSaveBanner(null);
      setServerIssues([]);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Re-extraction failed.");
    } finally {
      setLoadingDoc(false);
    }
  };

  const handleSaveForm = async (payload: FormRecordPayload) => {
    if (!doc) return;
    setSavingForm(true);
    setServerIssues([]);
    setSaveBanner(null);
    try {
      const res = await saveFormRecord(doc.document_id, payload);
      setServerIssues(res.validation_issues);
      setDoc((prev) =>
        prev
          ? {
              ...prev,
              saved_record: res.record,
              saved_at: res.saved_at,
              edited_fields: res.edited_fields,
            }
          : prev,
      );
      const editSummary =
        res.edited_fields.length > 0
          ? ` (${res.edited_fields.length} field${res.edited_fields.length > 1 ? "s" : ""} edited)`
          : " (no manual edits needed)";
      setSaveBanner(`Verified record saved to database${editSummary}.`);
    } catch (err) {
      if (err instanceof ApiError && err.issues) {
        setServerIssues(err.issues);
      } else {
        setServerIssues([
          {
            field: "form",
            severity: "error",
            message: err instanceof Error ? err.message : "Save failed.",
          },
        ]);
      }
    } finally {
      setSavingForm(false);
    }
  };

  const handleAsk = async (question: string) => {
    if (!doc) return;
    const optimisticUserMsg: ChatMessageRecord = {
      id: Date.now(),
      role: "user",
      content: question,
      found_in_document: null,
      citations: [],
      provider: null,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);
    setAsking(true);
    setChatError(null);
    try {
      const res = await askDocument(doc.document_id, question, sessionApiKey);
      const assistantMsg: ChatMessageRecord = {
        id: Date.now() + 1,
        role: "assistant",
        content: res.answer,
        found_in_document: res.found_in_document,
        citations: res.citations,
        provider: res.provider,
        created_at: new Date().toISOString(),
        retrieved_chunks: res.retrieved_chunks,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      if (res.citations.length > 0) {
        setActivePage(res.citations[0].page_number);
        setHighlight({
          pageNumber: res.citations[0].page_number,
          quote: res.citations[0].quote,
          label: res.citations[0].section || "AI Citation",
        });
      }
    } catch (err) {
      setChatError(err instanceof Error ? err.message : "Failed to query document.");
    } finally {
      setAsking(false);
    }
  };

  const handleCite = (target: ActiveHighlight) => {
    setActivePage(target.pageNumber);
    setHighlight(target);
  };

  const openRecordsModal = async () => {
    try {
      const list = await listSavedRecords();
      setSavedRecords(list);
    } catch {
      setSavedRecords([]);
    }
    setRecordsOpen(true);
  };

  const geminiActive = Boolean(sessionApiKey.trim() || health?.gemini_configured);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">
            <ShieldCheck size={20} />
          </div>
          <div>
            <div className="brand-title">LicenceLens AI</div>
            <div className="brand-sub">Driving Licence OCR &middot; Structured Extraction &middot; Grounded Q&amp;A</div>
          </div>
        </div>

        <div className="topbar-actions">
          <span className={`pill ${geminiActive ? "pill-success" : "pill-warning"}`}>
            <Sparkles size={13} />
            {geminiActive
              ? `Gemini AI (${health?.model || "gemini-3.8-flash"})`
              : "Local RapidOCR + RAG"}
          </span>

          <button type="button" className="btn btn-sm" onClick={() => setSettingsOpen(true)}>
            <KeyRound size={14} /> API Key
          </button>

          <button type="button" className="btn btn-sm" onClick={openRecordsModal}>
            <Database size={14} /> Saved Records
          </button>

          {doc && (
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => {
                setDoc(null);
                setUploadError(null);
              }}
            >
              <FilePlus2 size={14} /> New Upload
            </button>
          )}
        </div>
      </header>

      <main className="main-content">
        {!doc ? (
          <UploadPanel
            samples={samples}
            loading={loadingDoc}
            error={uploadError}
            onUploadFile={handleUploadFile}
            onLoadSample={handleLoadSample}
          />
        ) : (
          <>
            <div className="workspace-toolbar">
              <div className="doc-meta">
                <span style={{ fontWeight: 700, fontSize: "0.96rem" }}>{doc.filename}</span>
                <span className="pill">{(doc.file_size / 1024).toFixed(1)} KB</span>
                <span className="pill pill-primary">{doc.extraction_provider}</span>
                {doc.saved_at && <span className="pill pill-success">Saved</span>}
              </div>

              <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                <div className="mobile-only-tabs tabs-bar" style={{ marginBottom: 0 }}>
                  <button
                    type="button"
                    className={`btn btn-sm ${mobileTab === "form" ? "btn-primary" : ""}`}
                    onClick={() => setMobileTab("form")}
                  >
                    Form
                  </button>
                  <button
                    type="button"
                    className={`btn btn-sm ${mobileTab === "chat" ? "btn-primary" : ""}`}
                    onClick={() => setMobileTab("chat")}
                  >
                    Ask AI ({messages.filter((m) => m.role === "assistant").length})
                  </button>
                </div>

                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={loadingDoc}
                  onClick={handleReExtract}
                  title="Re-run AI extraction with current provider"
                >
                  <RefreshCw size={14} className={loadingDoc ? "spin" : ""} />
                  Re-extract
                </button>
              </div>
            </div>

            {uploadError && (
              <div className="alert alert-error" style={{ marginBottom: "0.85rem" }}>
                <span>{uploadError}</span>
              </div>
            )}

            <div className="workspace-grid three-col">
              <DocumentViewer
                filename={doc.filename}
                pages={doc.pages}
                activePage={activePage}
                highlight={highlight}
                onPageChange={setActivePage}
                onClearHighlight={() => setHighlight(null)}
              />

              <div style={{ display: mobileTab === "form" ? "block" : undefined }} className={mobileTab !== "form" ? "desktop-show-form" : ""}>
                <LicenceForm
                  doc={doc}
                  saving={savingForm}
                  onSave={handleSaveForm}
                  onCite={handleCite}
                  serverIssues={serverIssues}
                  saveBanner={saveBanner}
                />
              </div>

              <div style={{ display: mobileTab === "chat" ? "block" : undefined }} className={mobileTab !== "chat" ? "desktop-show-chat" : ""}>
                <AskDocumentChat
                  messages={messages}
                  asking={asking}
                  error={chatError}
                  onAsk={handleAsk}
                  onCite={handleCite}
                />
              </div>
            </div>
          </>
        )}
      </main>

      <SavedRecordsModal
        open={recordsOpen}
        records={savedRecords}
        onClose={() => setRecordsOpen(false)}
        onOpenDocument={handleOpenSavedDoc}
      />

      <SettingsModal
        open={settingsOpen}
        health={health}
        sessionApiKey={sessionApiKey}
        onSaveApiKey={setSessionApiKey}
        onClose={() => setSettingsOpen(false)}
      />
    </div>
  );
};

export default App;
