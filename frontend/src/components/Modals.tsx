import React, { useState } from "react";
import { Database, KeyRound, ShieldCheck, X } from "lucide-react";
import type { HealthStatus, SavedRecordSummary } from "../types";

interface SavedRecordsModalProps {
  open: boolean;
  records: SavedRecordSummary[];
  onClose: () => void;
  onOpenDocument: (docId: string) => void;
}

export const SavedRecordsModal: React.FC<SavedRecordsModalProps> = ({
  open,
  records,
  onClose,
  onOpenDocument,
}) => {
  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.9rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontWeight: 700, fontSize: "1rem" }}>
            <Database size={18} color="#2563eb" />
            <span>Saved Verified Licence Records</span>
          </div>
          <button type="button" className="btn btn-sm btn-ghost" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        {records.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: "0.88rem" }}>
            No verified records saved yet. Upload or load a sample driving licence, review the fields, and click &ldquo;Save Verified Record&rdquo;.
          </p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
            {records.map((rec) => (
              <div
                key={rec.document_id}
                style={{
                  border: "1px solid var(--border)",
                  borderRadius: "10px",
                  padding: "0.75rem",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: "0.75rem",
                  flexWrap: "wrap",
                }}
              >
                <div>
                  <div style={{ fontWeight: 700, fontSize: "0.92rem" }}>
                    {rec.full_name || "Unnamed Holder"} &middot;{" "}
                    <span style={{ color: "var(--primary)" }}>{rec.licence_number}</span>
                  </div>
                  <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                    {rec.filename} &middot; Expiry: {rec.date_of_expiry || "—"} &middot; Edited fields:{" "}
                    {rec.edited_fields.length > 0 ? rec.edited_fields.join(", ") : "None"}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  onClick={() => {
                    onOpenDocument(rec.document_id);
                    onClose();
                  }}
                >
                  Open
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

interface SettingsModalProps {
  open: boolean;
  health: HealthStatus | null;
  sessionApiKey: string;
  onSaveApiKey: (key: string) => void;
  onClose: () => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  open,
  health,
  sessionApiKey,
  onSaveApiKey,
  onClose,
}) => {
  const [draft, setDraft] = useState(sessionApiKey);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.9rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontWeight: 700, fontSize: "1rem" }}>
            <KeyRound size={18} color="#2563eb" />
            <span>AI Provider Settings</span>
          </div>
          <button type="button" className="btn btn-sm btn-ghost" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem", fontSize: "0.86rem" }}>
          <div className="alert alert-success">
            <ShieldCheck size={17} style={{ flexShrink: 0, marginTop: "2px" }} />
            <div>
              <strong>Backend Env Key:</strong>{" "}
              {health?.gemini_configured
                ? `Configured (${health.model})`
                : "Not set in .env — Local RapidOCR + Grounded RAG fallback is active."}
            </div>
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="gemini-key-input">
              Optional Session Gemini API Key (Memory-only, never stored in browser storage)
            </label>
            <input
              id="gemini-key-input"
              type="password"
              className="field-input"
              placeholder="Paste AIza... key to use Gemini multimodal AI for this session"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
            />
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem" }}>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => {
                setDraft("");
                onSaveApiKey("");
                onClose();
              }}
            >
              Clear Key
            </button>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => {
                onSaveApiKey(draft.trim());
                onClose();
              }}
            >
              Apply for Session
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
