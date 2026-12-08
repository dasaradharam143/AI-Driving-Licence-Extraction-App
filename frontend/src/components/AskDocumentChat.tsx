import React, { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  HelpCircle,
  Loader2,
  MapPin,
  MessageSquareText,
  Send,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import type { ActiveHighlight, ChatMessageRecord } from "../types";

interface AskDocumentChatProps {
  messages: ChatMessageRecord[];
  asking: boolean;
  error: string | null;
  onAsk: (question: string) => Promise<void>;
  onCite: (highlight: ActiveHighlight) => void;
}

const SUGGESTED_QUESTIONS = [
  "What is the licence expiry date?",
  "What vehicles is this person authorised to drive?",
  "What is the licence number?",
  "Are there any restrictions or endorsements?",
  "What is the holder's passport number?",
];

function renderFormattedText(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export const AskDocumentChat: React.FC<AskDocumentChatProps> = ({
  messages,
  asking,
  error,
  onAsk,
  onCite,
}) => {
  const [input, setInput] = useState("");
  const [expandedChunksId, setExpandedChunksId] = useState<number | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, asking]);

  const submitQuestion = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed || asking) return;
    setInput("");
    await onAsk(trimmed);
  };

  return (
    <section className="panel" aria-label="Ask the Document AI Q&A">
      <div className="panel-header">
        <div className="panel-title">
          <MessageSquareText size={17} color="#2563eb" />
          <span>Ask the Document</span>
        </div>
        <span className="pill pill-primary">Strictly Grounded RAG</span>
      </div>

      <div className="chat-panel-body">
        <div className="chat-suggestions">
          {SUGGESTED_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              className="chip-btn"
              disabled={asking}
              onClick={() => submitQuestion(q)}
            >
              {q}
            </button>
          ))}
        </div>

        <div className="chat-messages">
          {messages.length === 0 && (
            <div
              style={{
                margin: "auto",
                textAlign: "center",
                maxWidth: "330px",
                color: "var(--text-muted)",
                fontSize: "0.86rem",
              }}
            >
              <HelpCircle size={28} style={{ marginBottom: "0.45rem", color: "#94a3b8" }} />
              <div style={{ fontWeight: 600, color: "var(--text-secondary)", marginBottom: "0.25rem" }}>
                Ask anything about the uploaded licence
              </div>
              Answers cite the exact page &amp; snippet, and refuse to guess when information is absent.
            </div>
          )}

          {messages.map((msg) => (
            <div key={msg.id} className={`chat-bubble ${msg.role}`}>
              <div style={{ whiteSpace: "pre-wrap" }}>{renderFormattedText(msg.content)}</div>

              {msg.role === "assistant" && (
                <div style={{ marginTop: "0.5rem" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", flexWrap: "wrap" }}>
                    {msg.found_in_document ? (
                      <span className="pill pill-success">
                        <ShieldCheck size={12} /> Grounded in Document
                      </span>
                    ) : (
                      <span className="pill pill-warning">
                        <ShieldAlert size={12} /> Not in Document
                      </span>
                    )}
                    {msg.provider && <span className="pill">{msg.provider}</span>}
                  </div>

                  {msg.citations && msg.citations.length > 0 && (
                    <div className="citation-list">
                      {msg.citations.map((cite, cIdx) => (
                        <button
                          key={cIdx}
                          type="button"
                          className="source-btn"
                          onClick={() =>
                            onCite({
                              pageNumber: cite.page_number,
                              quote: cite.quote,
                              label: cite.section || "Citation",
                            })
                          }
                          title={cite.quote}
                        >
                          <MapPin size={11} />
                          Page {cite.page_number}: &ldquo;{cite.quote}&rdquo;
                        </button>
                      ))}
                    </div>
                  )}

                  {msg.retrieved_chunks && msg.retrieved_chunks.length > 0 && (
                    <div style={{ marginTop: "0.45rem" }}>
                      <button
                        type="button"
                        className="btn btn-sm btn-ghost"
                        style={{ padding: "0.15rem 0.35rem", fontSize: "0.72rem" }}
                        onClick={() =>
                          setExpandedChunksId((prev) => (prev === msg.id ? null : msg.id))
                        }
                      >
                        {expandedChunksId === msg.id ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                        Retrieved RAG Chunks ({msg.retrieved_chunks.length})
                      </button>
                      {expandedChunksId === msg.id && (
                        <div
                          style={{
                            marginTop: "0.35rem",
                            background: "#fff",
                            border: "1px solid var(--border)",
                            borderRadius: "8px",
                            padding: "0.5rem",
                            fontSize: "0.74rem",
                            display: "flex",
                            flexDirection: "column",
                            gap: "0.4rem",
                          }}
                        >
                          {msg.retrieved_chunks.map((ch) => (
                            <div key={ch.chunk_id} style={{ borderBottom: "1px dashed var(--border)", paddingBottom: "0.3rem" }}>
                              <strong>Page {ch.page_number} · {ch.section}</strong>
                              <div style={{ color: "var(--text-secondary)", whiteSpace: "pre-wrap" }}>{ch.text}</div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}

          {asking && (
            <div className="chat-bubble assistant" style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
              <Loader2 size={15} className="spin" />
              <span>Checking document pages &amp; citations...</span>
            </div>
          )}

          {error && (
            <div className="alert alert-error">
              <span>{error}</span>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form
          className="chat-input-row"
          onSubmit={(e) => {
            e.preventDefault();
            submitQuestion(input);
          }}
        >
          <input
            type="text"
            className="field-input"
            placeholder="Ask a question about this driving licence..."
            value={input}
            maxLength={1000}
            disabled={asking}
            onChange={(e) => setInput(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={asking || !input.trim()}>
            <Send size={15} />
            Ask
          </button>
        </form>
      </div>
    </section>
  );
};
