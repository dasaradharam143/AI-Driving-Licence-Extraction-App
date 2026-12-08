import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  Download,
  MapPin,
  Plus,
  RotateCcw,
  Save,
  Trash2,
} from "lucide-react";
import type {
  ActiveHighlight,
  AdditionalDetail,
  DocumentResponse,
  ExtractedField,
  FormRecordPayload,
  ValidationIssue,
} from "../types";

interface LicenceFormProps {
  doc: DocumentResponse;
  saving: boolean;
  onSave: (payload: FormRecordPayload) => Promise<void>;
  onCite: (highlight: ActiveHighlight) => void;
  serverIssues: ValidationIssue[];
  saveBanner: string | null;
}

function buildInitialRecord(doc: DocumentResponse): FormRecordPayload {
  if (doc.saved_record) {
    return doc.saved_record;
  }
  const ex = doc.extraction;
  return {
    full_name: ex.full_name.value || "",
    licence_number: ex.licence_number.value || "",
    date_of_birth: ex.date_of_birth.value || "",
    date_of_issue: ex.date_of_issue.value || "",
    date_of_expiry: ex.date_of_expiry.value || "",
    address: ex.address.value || "",
    vehicle_classes: ex.vehicle_classes.value || "",
    issuing_authority: ex.issuing_authority.value || "",
    additional_details: ex.additional_details.map((d) => ({ ...d })),
    notes: "",
  };
}

function confidencePill(field: ExtractedField, isEdited: boolean) {
  if (isEdited) {
    return <span className="pill pill-primary">User Edited</span>;
  }
  if (!field.value) {
    return <span className="pill">Not Found</span>;
  }
  if (field.confidence === "high") {
    return <span className="pill pill-success">High</span>;
  }
  if (field.confidence === "medium") {
    return <span className="pill pill-warning">Medium</span>;
  }
  return <span className="pill pill-danger">Low</span>;
}

export const LicenceForm: React.FC<LicenceFormProps> = ({
  doc,
  saving,
  onSave,
  onCite,
  serverIssues,
  saveBanner,
}) => {
  const [form, setForm] = useState<FormRecordPayload>(() => buildInitialRecord(doc));
  const [clientError, setClientError] = useState<string | null>(null);

  useEffect(() => {
    setForm(buildInitialRecord(doc));
    setClientError(null);
  }, [doc.document_id, doc.extraction]);

  const ex = doc.extraction;

  const isFieldEdited = (key: keyof FormRecordPayload, extracted: ExtractedField) => {
    const cur = String(form[key] ?? "").trim();
    const orig = String(extracted.value ?? "").trim();
    return cur !== orig;
  };

  const issueForField = (fieldKey: string) =>
    serverIssues.find((i) => i.field === fieldKey);

  const handleFieldChange = (key: keyof FormRecordPayload, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setClientError(null);
  };

  const handleReset = () => {
    setForm({
      full_name: ex.full_name.value || "",
      licence_number: ex.licence_number.value || "",
      date_of_birth: ex.date_of_birth.value || "",
      date_of_issue: ex.date_of_issue.value || "",
      date_of_expiry: ex.date_of_expiry.value || "",
      address: ex.address.value || "",
      vehicle_classes: ex.vehicle_classes.value || "",
      issuing_authority: ex.issuing_authority.value || "",
      additional_details: ex.additional_details.map((d) => ({ ...d })),
      notes: "",
    });
    setClientError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.full_name.trim() || !form.licence_number.trim()) {
      setClientError("Full Name and Driving Licence Number are required before saving.");
      return;
    }
    setClientError(null);
    await onSave(form);
  };

  const handleExportJson = () => {
    const blob = new Blob([JSON.stringify(form, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `verified-licence-${doc.document_id.slice(0, 8)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const updateDetail = (idx: number, patch: Partial<AdditionalDetail>) => {
    setForm((prev) => {
      const next = [...prev.additional_details];
      next[idx] = { ...next[idx], ...patch };
      return { ...prev, additional_details: next };
    });
  };

  const addDetail = () => {
    setForm((prev) => ({
      ...prev,
      additional_details: [...prev.additional_details, { label: "", value: "" }],
    }));
  };

  const removeDetail = (idx: number) => {
    setForm((prev) => ({
      ...prev,
      additional_details: prev.additional_details.filter((_, i) => i !== idx),
    }));
  };

  const standardFields: Array<{
    key: keyof FormRecordPayload;
    label: string;
    extracted: ExtractedField;
    multiline?: boolean;
    span2?: boolean;
    required?: boolean;
    placeholder?: string;
  }> = [
    { key: "full_name", label: "Full Name", extracted: ex.full_name, required: true, placeholder: "e.g. Eleanor May Thornton" },
    { key: "licence_number", label: "Driving Licence Number", extracted: ex.licence_number, required: true, placeholder: "e.g. THORN908142EM9AB" },
    { key: "date_of_birth", label: "Date of Birth", extracted: ex.date_of_birth, placeholder: "DD/MM/YYYY" },
    { key: "issuing_authority", label: "Issuing Authority", extracted: ex.issuing_authority, placeholder: "e.g. DVLA Swansea" },
    { key: "date_of_issue", label: "Date of Issue", extracted: ex.date_of_issue, placeholder: "DD/MM/YYYY" },
    { key: "date_of_expiry", label: "Date of Expiry", extracted: ex.date_of_expiry, placeholder: "DD/MM/YYYY" },
    { key: "vehicle_classes", label: "Vehicle / Class of Licence", extracted: ex.vehicle_classes, span2: true, placeholder: "e.g. AM, A, B1, B" },
    { key: "address", label: "Address", extracted: ex.address, multiline: true, span2: true, placeholder: "Full residential address" },
  ];

  return (
    <section className="panel" aria-label="Extracted driving licence form">
      <div className="panel-header">
        <div className="panel-title">
          <ClipboardCheck size={17} color="#059669" />
          <span>Review &amp; Edit Form</span>
        </div>
        <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
          <button type="button" className="btn btn-sm" onClick={handleReset} title="Reset edits to AI extraction">
            <RotateCcw size={13} /> Reset
          </button>
          <button type="button" className="btn btn-sm" onClick={handleExportJson} title="Download verified JSON">
            <Download size={13} /> JSON
          </button>
        </div>
      </div>

      <form className="panel-body" onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
        {saveBanner && (
          <div className="alert alert-success">
            <CheckCircle2 size={17} style={{ flexShrink: 0, marginTop: "2px" }} />
            <span>{saveBanner}</span>
          </div>
        )}

        {clientError && (
          <div className="alert alert-error">
            <AlertCircle size={17} style={{ flexShrink: 0, marginTop: "2px" }} />
            <span>{clientError}</span>
          </div>
        )}

        {serverIssues.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
            {serverIssues.map((issue, i) => (
              <div key={i} className={`alert ${issue.severity === "error" ? "alert-error" : "alert-warning"}`}>
                <AlertCircle size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{issue.message}</span>
              </div>
            ))}
          </div>
        )}

        <div className="form-grid two-col">
          {standardFields.map((f) => {
            const edited = isFieldEdited(f.key, f.extracted);
            const issue = issueForField(f.key);
            const value = String(form[f.key] ?? "");

            return (
              <div key={f.key} className={`field-group ${f.span2 ? "span-2" : ""}`}>
                <div className="field-label-row">
                  <label className="field-label" htmlFor={`field-${f.key}`}>
                    {f.label} {f.required && <span style={{ color: "var(--danger)" }}>*</span>}
                  </label>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.3rem" }}>
                    {f.extracted.source_page && (
                      <button
                        type="button"
                        className="source-btn"
                        onClick={() =>
                          onCite({
                            pageNumber: f.extracted.source_page!,
                            quote: f.extracted.source_quote || value || f.label,
                            label: f.label,
                          })
                        }
                        title={f.extracted.source_quote || `View Page ${f.extracted.source_page}`}
                      >
                        <MapPin size={11} />
                        Page {f.extracted.source_page}
                        {f.extracted.source_quote ? ` · ${f.extracted.source_quote}` : ""}
                      </button>
                    )}
                    {confidencePill(f.extracted, edited)}
                  </div>
                </div>

                {f.multiline ? (
                  <textarea
                    id={`field-${f.key}`}
                    rows={2}
                    className={`field-textarea ${issue?.severity === "error" ? "has-error" : ""}`}
                    value={value}
                    placeholder={f.placeholder}
                    onChange={(e) => handleFieldChange(f.key, e.target.value)}
                  />
                ) : (
                  <input
                    id={`field-${f.key}`}
                    type="text"
                    className={`field-input ${issue?.severity === "error" ? "has-error" : ""}`}
                    value={value}
                    placeholder={f.placeholder}
                    onChange={(e) => handleFieldChange(f.key, e.target.value)}
                  />
                )}
              </div>
            );
          })}
        </div>

        {ex.vehicle_entitlements.length > 0 && (
          <div>
            <div className="field-label" style={{ marginBottom: "0.3rem" }}>
              Authorised Vehicle Entitlements Breakdown
            </div>
            <div style={{ overflowX: "auto" }}>
              <table className="entitlements-table">
                <thead>
                  <tr>
                    <th>Class</th>
                    <th>Description</th>
                    <th>Valid</th>
                    <th>Codes</th>
                    <th>Src</th>
                  </tr>
                </thead>
                <tbody>
                  {ex.vehicle_entitlements.map((ent, idx) => (
                    <tr key={idx}>
                      <td><strong>{ent.category}</strong></td>
                      <td>{ent.description || "—"}</td>
                      <td>
                        {ent.valid_from || ent.valid_to
                          ? `${ent.valid_from || "?"} → ${ent.valid_to || "?"}`
                          : "—"}
                      </td>
                      <td>{ent.restrictions || "—"}</td>
                      <td>
                        {ent.source_page ? (
                          <button
                            type="button"
                            className="source-btn"
                            onClick={() =>
                              onCite({
                                pageNumber: ent.source_page!,
                                quote: `${ent.category} ${ent.description || ""} ${ent.restrictions || ""}`.trim(),
                                label: `Category ${ent.category}`,
                              })
                            }
                          >
                            P{ent.source_page}
                          </button>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <div>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.45rem" }}>
            <span className="field-label">Other Relevant Information</span>
            <button type="button" className="btn btn-sm" onClick={addDetail}>
              <Plus size={13} /> Add Field
            </button>
          </div>
          {form.additional_details.length === 0 ? (
            <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
              No extra attributes detected. Use &ldquo;Add Field&rdquo; if you want to record additional details.
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem" }}>
              {form.additional_details.map((item, idx) => (
                <div
                  key={idx}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "minmax(110px, 0.9fr) minmax(130px, 1.3fr) auto",
                    gap: "0.4rem",
                    alignItems: "center",
                  }}
                >
                  <input
                    type="text"
                    className="field-input"
                    placeholder="Field label"
                    value={item.label}
                    onChange={(e) => updateDetail(idx, { label: e.target.value })}
                  />
                  <input
                    type="text"
                    className="field-input"
                    placeholder="Value"
                    value={item.value}
                    onChange={(e) => updateDetail(idx, { value: e.target.value })}
                  />
                  <div style={{ display: "flex", alignItems: "center", gap: "0.25rem" }}>
                    {item.source_page && (
                      <button
                        type="button"
                        className="source-btn"
                        onClick={() =>
                          onCite({
                            pageNumber: item.source_page!,
                            quote: item.source_quote || `${item.label}: ${item.value}`,
                            label: item.label,
                          })
                        }
                        title={item.source_quote || `Page ${item.source_page}`}
                      >
                        P{item.source_page}
                      </button>
                    )}
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      onClick={() => removeDetail(idx)}
                      title="Remove detail"
                    >
                      <Trash2 size={14} color="#dc2626" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="field-group">
          <label className="field-label" htmlFor="field-notes">Reviewer Notes</label>
          <input
            id="field-notes"
            type="text"
            className="field-input"
            placeholder="Optional verification notes..."
            value={form.notes}
            onChange={(e) => handleFieldChange("notes", e.target.value)}
          />
        </div>

        <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem", paddingTop: "0.25rem" }}>
          <button type="submit" className="btn btn-success" disabled={saving}>
            <Save size={15} />
            {saving ? "Saving..." : "Save Verified Record"}
          </button>
        </div>
      </form>
    </section>
  );
};
