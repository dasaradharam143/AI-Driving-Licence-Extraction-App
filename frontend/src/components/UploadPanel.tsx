import React, { useRef, useState } from "react";
import { FileText, Image as ImageIcon, Loader2, ShieldCheck, Sparkles, UploadCloud } from "lucide-react";
import type { SampleInfo } from "../types";

interface UploadPanelProps {
  samples: SampleInfo[];
  loading: boolean;
  error: string | null;
  onUploadFile: (file: File) => void;
  onLoadSample: (sampleId: string) => void;
}

export const UploadPanel: React.FC<UploadPanelProps> = ({
  samples,
  loading,
  error,
  onUploadFile,
  onLoadSample,
}) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0 || loading) return;
    onUploadFile(files[0]);
  };

  return (
    <div className="upload-hero">
      <div className="hero-header">
        <h1>AI Driving Licence Reader &amp; Document Q&amp;A</h1>
        <p>
          Upload a driving licence image or PDF to extract structured fields, verify side-by-side,
          edit &amp; save records, and ask grounded questions with page citations.
        </p>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          <span>{error}</span>
        </div>
      )}

      <div
        className={`dropzone ${dragging ? "dragging" : ""}`}
        onClick={() => !loading && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/png,image/jpeg,image/webp"
          style={{ display: "none" }}
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="dropzone-icon">
          {loading ? <Loader2 size={28} className="spin" /> : <UploadCloud size={28} />}
        </div>
        <div style={{ fontWeight: 700, fontSize: "1.05rem", marginBottom: "0.35rem" }}>
          {loading ? "Reading & extracting driving licence..." : "Drop driving licence file here or click to browse"}
        </div>
        <div style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
          Supports PDF (multi-page), PNG, JPG, JPEG, WEBP &middot; Max 10 MB &middot; Validated by file signature
        </div>
      </div>

      <div>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: "0.65rem",
            flexWrap: "wrap",
            gap: "0.5rem",
          }}
        >
          <span style={{ fontWeight: 700, fontSize: "0.9rem", color: "var(--text-secondary)" }}>
            Or test immediately with built-in sample driving licences
          </span>
          <span className="pill">
            <ShieldCheck size={14} /> Synthetic test fixtures
          </span>
        </div>

        <div className="samples-grid">
          {samples.map((sample) => (
            <div key={sample.id} className="sample-card">
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", marginBottom: "0.35rem" }}>
                  {sample.mime_type === "application/pdf" ? (
                    <FileText size={18} color="#2563eb" />
                  ) : (
                    <ImageIcon size={18} color="#059669" />
                  )}
                  <h3 style={{ margin: 0 }}>{sample.title}</h3>
                </div>
                <p>{sample.description}</p>
              </div>
              <button
                type="button"
                className="btn btn-primary"
                disabled={loading}
                onClick={() => onLoadSample(sample.id)}
              >
                <Sparkles size={15} />
                Load &amp; Extract Sample
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
