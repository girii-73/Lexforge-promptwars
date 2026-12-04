"use client";

import React, { useState } from "react";
import type { CitationAuditEntry, RetrievalLogEntry, RightsGuardEntry } from "@/types/lexforge";

interface CitationAuditPanelProps {
  citationAudit: CitationAuditEntry[];
  rightsGuardAudit: RightsGuardEntry[];
  retrievalLog: RetrievalLogEntry[];
  droppedCount: number;
}

export function CitationAuditPanel({
  citationAudit,
  rightsGuardAudit,
  retrievalLog,
  droppedCount,
}: CitationAuditPanelProps) {
  const [expanded, setExpanded] = useState(false);

  const rejectedCitations = citationAudit.filter((a) => a.status === "rejected");
  const blockedByRightsGuard = rightsGuardAudit.filter((r) => r.decision !== "passed");

  return (
    <section className="card" aria-labelledby="audit-heading">
      <div className="section-header">
        <div>
          <h2 id="audit-heading">Citation Verifier, Rights Guard &amp; Retrieval Audit</h2>
          <p className="muted">
            Deterministic no-LLM verification gates ensuring 100% corpus substring accuracy and
            immutable mandatory rights.
          </p>
        </div>
        <div className="trace-meta">
          <span className="badge badge-verified">
            {citationAudit.length - rejectedCitations.length} verified gates
          </span>
          <span className={`badge ${droppedCount > 0 ? "badge-critical" : "badge-low"}`}>
            {droppedCount} ungrounded dropped
          </span>
          <span className="pill">{rightsGuardAudit.length} Rights Guard checks</span>
          <button
            type="button"
            className="btn-secondary"
            aria-expanded={expanded}
            aria-controls="audit-details-region"
            onClick={() => setExpanded((p) => !p)}
          >
            {expanded ? "Hide Audit Logs" : "Inspect Audit Logs"}
          </button>
        </div>
      </div>

      {expanded && (
        <div id="audit-details-region" className="accordion-panel">
          <h3>Per-Run Retrieval Log ({retrievalLog.length} queries)</h3>
          <ul className="citation-list">
            {retrievalLog.map((entry, idx) => (
              <li key={`ret-${idx}`} className="citation-row">
                <div>
                  <strong>[{entry.jurisdiction ?? "ALL"}]</strong> Query:{" "}
                  <code>{entry.query.slice(0, 90)}</code>
                </div>
                <span className="pill">
                  Returned {entry.section_ids_returned.length}:{" "}
                  {entry.section_ids_returned.join(", ") || "none"}
                </span>
              </li>
            ))}
          </ul>

          <h3 style={{ marginTop: "1rem" }}>
            Rights Guard Decisions ({rightsGuardAudit.length} checked, {blockedByRightsGuard.length}{" "}
            rejected/rewritten)
          </h3>
          <ul className="citation-list">
            {rightsGuardAudit.map((rg, idx) => (
              <li key={`rg-${idx}`} className="citation-row">
                <div>
                  <strong>[{rg.decision.toUpperCase()}]</strong> {rg.target_type}{" "}
                  {rg.target_item_id} against {rg.mandatory_section_id} ({rg.topic})
                  <div className="field-hint">{rg.reason}</div>
                </div>
                {rg.parsed_limit_hours !== null && (
                  <span className="pill">Limit: {rg.parsed_limit_hours}h</span>
                )}
              </li>
            ))}
          </ul>

          {rejectedCitations.length > 0 && (
            <>
              <h3 style={{ marginTop: "1rem" }}>Rejected / Dropped Uncited Claims</h3>
              <ul className="citation-list">
                {rejectedCitations.map((rej, idx) => (
                  <li key={`rej-${idx}`} className="citation-row">
                    <div>
                      <strong>[{rej.item_type}]</strong> {rej.item_id} ({rej.section_id}) —{" "}
                      {rej.reason}
                    </div>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </section>
  );
}
