import React, { useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Eye,
  FileSearch,
  Highlighter,
  RotateCw,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { ActiveHighlight, PageContent } from "../types";

interface DocumentViewerProps {
  filename: string;
  pages: PageContent[];
  activePage: number;
  highlight: ActiveHighlight | null;
  onPageChange: (page: number) => void;
  onClearHighlight: () => void;
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({
  filename,
  pages,
  activePage,
  highlight,
  onPageChange,
  onClearHighlight,
}) => {
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);
  const [showOcr, setShowOcr] = useState(false);

  const currentPage = pages.find((p) => p.page_number === activePage) || pages[0];

  useEffect(() => {
    setZoom(1);
    setRotation(0);
  }, [filename]);

  if (!currentPage) return null;

  return (
    <section className="panel" aria-label="Uploaded document viewer">
      <div className="panel-header">
        <div className="panel-title">
          <FileSearch size={17} color="#2563eb" />
          <span>Document View</span>
          <span className="pill">{pages.length} {pages.length === 1 ? "Page" : "Pages"}</span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.3rem", flexWrap: "wrap" }}>
          {pages.length > 1 && (
            <div style={{ display: "inline-flex", alignItems: "center", gap: "0.2rem", marginRight: "0.25rem" }}>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => onPageChange(Math.max(1, activePage - 1))}
                disabled={activePage <= 1}
                title="Previous page"
              >
                <ChevronLeft size={14} />
              </button>
              <span style={{ fontSize: "0.78rem", fontWeight: 600, padding: "0 0.25rem" }}>
                Page {activePage} / {pages.length}
              </span>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => onPageChange(Math.min(pages.length, activePage + 1))}
                disabled={activePage >= pages.length}
                title="Next page"
              >
                <ChevronRight size={14} />
              </button>
            </div>
          )}

          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setZoom((z) => Math.max(0.5, Number((z - 0.15).toFixed(2))))}
            title="Zoom out"
          >
            <ZoomOut size={14} />
          </button>
          <span style={{ fontSize: "0.75rem", minWidth: "38px", textAlign: "center", fontWeight: 600 }}>
            {Math.round(zoom * 100)}%
          </span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setZoom((z) => Math.min(2.2, Number((z + 0.15).toFixed(2))))}
            title="Zoom in"
          >
            <ZoomIn size={14} />
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setRotation((r) => (r + 90) % 360)}
            title="Rotate 90 degrees"
          >
            <RotateCw size={14} />
          </button>
          <button
            type="button"
            className={`btn btn-sm ${showOcr ? "btn-primary" : ""}`}
            onClick={() => setShowOcr((s) => !s)}
            title="Inspect OCR text for current page"
          >
            <Eye size={14} />
            OCR Text
          </button>
        </div>
      </div>

      {highlight && highlight.pageNumber === currentPage.page_number && (
        <div className="highlight-banner">
          <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", minWidth: 0 }}>
            <Highlighter size={15} style={{ flexShrink: 0 }} />
            <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
              <strong>Source (Page {highlight.pageNumber}{highlight.label ? ` · ${highlight.label}` : ""}):</strong>{" "}
              &ldquo;{highlight.quote}&rdquo;
            </span>
          </div>
          <button
            type="button"
            className="btn btn-sm btn-ghost"
            onClick={onClearHighlight}
            title="Dismiss source banner"
          >
            <X size={14} />
          </button>
        </div>
      )}

      <div className="viewer-stage">
        <img
          src={currentPage.image_url}
          alt={`${filename} page ${currentPage.page_number}`}
          style={{
            transform: `scale(${zoom}) rotate(${rotation}deg)`,
          }}
        />
      </div>

      {showOcr && (
        <div className="ocr-drawer">
          <div style={{ fontWeight: 700, marginBottom: "0.35rem", color: "var(--text)" }}>
            Extracted Text Layer / OCR (Page {currentPage.page_number})
          </div>
          {currentPage.ocr_text ? (
            currentPage.ocr_text
          ) : (
            <em>No raw OCR text captured for this page.</em>
          )}
        </div>
      )}
    </section>
  );
};
