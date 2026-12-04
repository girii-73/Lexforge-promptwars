"use client";

import React, { useState } from "react";
import { submitAmendment } from "@/lib/api";
import type { AmendmentInput, AmendmentPreset, AnalysisReport, SpecDiff } from "@/types/lexforge";

interface AmendmentPanelProps {
  amendmentPresets: AmendmentPreset[];
  activeRunId: string | null;
  isAnalyzing: boolean;
  report: AnalysisReport | null;
  midRunEvents: Array<{ event: string; summary: string }>;
  onReportAmended: (updatedReport: AnalysisReport) => void;
}

export function AmendmentPanel({
  amendmentPresets,
  activeRunId,
  isAnalyzing,
  report,
  midRunEvents,
  onReportAmended,
}: AmendmentPanelProps) {
  const defaultPreset = amendmentPresets[0];
  const [targetSectionId, setTargetSectionId] = useState(defaultPreset?.target_section_id ?? "");
  const [operation, setOperation] = useState<"modify" | "insert" | "repeal">(
    defaultPreset?.operation ?? "modify"
  );
  const [newText, setNewText] = useState(defaultPreset?.new_text ?? "");
  const [label, setLabel] = useState(defaultPreset?.label ?? "SIMULATED AMENDMENT");
  const [submitting, setSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [jsonMode, setJsonMode] = useState(false);
  const [rawJson, setRawJson] = useState("");

  const loadPreset = (preset: AmendmentPreset) => {
    setTargetSectionId(preset.target_section_id);
    setOperation(preset.operation);
    setNewText(preset.new_text);
    setLabel(preset.label);
    setErrorMsg(null);
  };

  const handleInject = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);

    let payloadAmendment: AmendmentInput;
    if (jsonMode && rawJson.trim()) {
      try {
        payloadAmendment = JSON.parse(rawJson) as AmendmentInput;
      } catch {
        setErrorMsg("Invalid amendment JSON.");
        return;
      }
    } else {
      if (!targetSectionId.trim()) {
        setErrorMsg("Enter a target section_id.");
        return;
      }
      payloadAmendment = {
        id: `AMD-${Date.now().toString().slice(-6)}`,
        target_section_id: targetSectionId.trim(),
        operation,
        new_text: newText,
        label: label.includes("SIMULATED AMENDMENT") ? label : `SIMULATED AMENDMENT: ${label}`,
      };
    }

    setSubmitting(true);
    try {
      const res = await submitAmendment({
        runId: isAnalyzing ? (activeRunId ?? undefined) : undefined,
        reportId: !isAnalyzing ? report?.report_id : undefined,
        amendment: payloadAmendment,
      });
      if (res.status === "queued_mid_run") {
        setStatusMsg(
          `SIMULATED AMENDMENT queued at checkpoint for active run ${res.run_id}; streaming selective re-evaluation...`
        );
      } else if (res.report) {
        onReportAmended(res.report);
        setStatusMsg(res.diff?.summary ?? "Applied simulated amendment and updated spec version.");
      }
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to apply simulated amendment.");
    } finally {
      setSubmitting(false);
    }
  };

  const latestDiff: SpecDiff | null = report?.latest_diff ?? null;

  return (
    <section className="card" aria-labelledby="amendment-heading">
      <div className="section-header">
        <div>
          <h2 id="amendment-heading">Inject Simulated Amendment (SIMULATED AMENDMENT)</h2>
          <p className="muted">
            Inject mid-run (while streaming) or post-run to re-evaluate ONLY impacted dependency
            graph items and diff Spec v1 &rarr; v2.
          </p>
        </div>
        <span className="badge badge-medium">SIMULATED AMENDMENT</span>
      </div>

      {amendmentPresets.length > 0 && (
        <div className="preset-bar">
          <span className="preset-label">Corpus-derived amendment preset:</span>
          <div className="preset-buttons">
            {amendmentPresets.map((preset) => (
              <button
                key={preset.id}
                type="button"
                className="btn-preset"
                onClick={() => loadPreset(preset)}
              >
                {preset.label}
              </button>
            ))}
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                setJsonMode((p) => !p);
                setRawJson(
                  JSON.stringify(
                    {
                      id: "AMD-CUSTOM",
                      target_section_id: targetSectionId,
                      operation,
                      new_text: newText,
                      label: "SIMULATED AMENDMENT",
                    },
                    null,
                    2
                  )
                );
              }}
            >
              {jsonMode ? "Switch to Form Editor" : "Paste Amendment JSON"}
            </button>
          </div>
        </div>
      )}

      <form onSubmit={handleInject} className="feature-form">
        {jsonMode ? (
          <div className="form-field">
            <label htmlFor="amendment-json-input">Amendment JSON</label>
            <textarea
              id="amendment-json-input"
              rows={5}
              value={rawJson}
              onChange={(e) => setRawJson(e.target.value)}
            />
          </div>
        ) : (
          <div className="form-grid">
            <div className="form-field">
              <label htmlFor="amend-target-id">Target Section ID</label>
              <input
                id="amend-target-id"
                type="text"
                value={targetSectionId}
                onChange={(e) => setTargetSectionId(e.target.value)}
              />
            </div>
            <div className="form-field">
              <label htmlFor="amend-op">Operation</label>
              <select
                id="amend-op"
                value={operation}
                onChange={(e) => setOperation(e.target.value as "modify" | "insert" | "repeal")}
              >
                <option value="modify">modify</option>
                <option value="insert">insert</option>
                <option value="repeal">repeal</option>
              </select>
            </div>
            <div className="form-field" style={{ gridColumn: "1 / -1" }}>
              <label htmlFor="amend-new-text">Simulated Amendment Text</label>
              <textarea
                id="amend-new-text"
                rows={3}
                value={newText}
                onChange={(e) => setNewText(e.target.value)}
              />
            </div>
          </div>
        )}

        <div className="form-actions">
          <button
            type="submit"
            className="btn-primary"
            disabled={submitting || (!isAnalyzing && !report)}
          >
            {isAnalyzing
              ? "Inject Simulated Amendment Mid-Run"
              : "Apply Simulated Amendment to Spec"}
          </button>
        </div>
      </form>

      {statusMsg && (
        <div role="status" className="disclaimer-banner" style={{ marginTop: "0.75rem" }}>
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div role="alert" className="alert-error" style={{ marginTop: "0.75rem" }}>
          {errorMsg}
        </div>
      )}

      {midRunEvents.length > 0 && (
        <div className="accordion-panel" style={{ marginTop: "0.75rem" }}>
          <h3>Mid-Run SSE Amendment Checkpoints</h3>
          <ul>
            {midRunEvents.map((ev, i) => (
              <li key={`mre-${i}`}>
                <strong>{ev.event}:</strong> {ev.summary}
              </li>
            ))}
          </ul>
        </div>
      )}

      {latestDiff && (
        <div
          className="alert-warning"
          style={{ marginTop: "0.75rem" }}
          role="region"
          aria-label="Specification version diff"
        >
          <h3>
            {latestDiff.label}: Spec v{latestDiff.from_version} &rarr; v{latestDiff.to_version}
          </h3>
          <p>{latestDiff.summary}</p>
          <ul>
            <li>
              <strong>Impacted Sections:</strong> {latestDiff.impacted_section_ids.join(", ")}
            </li>
            <li>
              <strong>Resolved Conflicts:</strong>{" "}
              {latestDiff.resolved_conflict_ids.join(", ") || "None"}
            </li>
            <li>
              <strong>Changed Conflicts:</strong>{" "}
              {latestDiff.changed_conflict_ids.join(", ") || "None"}
            </li>
            <li>
              <strong>New Conflicts:</strong> {latestDiff.new_conflict_ids.join(", ") || "None"}
            </li>
            <li>
              <strong>New Requirements:</strong>{" "}
              {latestDiff.new_requirement_ids.join(", ") || "None"}
            </li>
            <li>
              <strong>Unchanged Requirements (Not Recomputed):</strong>{" "}
              {latestDiff.unchanged_requirement_ids.join(", ") || "None"}
            </li>
          </ul>
        </div>
      )}
    </section>
  );
}
