"use client";

import React, { useMemo, useState } from "react";
import { ObligationStatusBadge, VerbatimVerifiedBadge } from "@/components/StatusBadge";
import type { ObligationMatrixEntry } from "@/types/lexforge";

interface ObligationMatrixProps {
  entries: ObligationMatrixEntry[];
  jurisdictions: string[];
  emptyNotices: Record<string, string>;
}

export const ObligationMatrix = React.memo(function ObligationMatrix({
  entries,
  jurisdictions,
  emptyNotices,
}: ObligationMatrixProps) {
  const [selectedJurisdiction, setSelectedJurisdiction] = useState<string>("ALL");

  const filteredEntries = useMemo(() => {
    if (selectedJurisdiction === "ALL") return entries;
    return entries.filter((entry) => entry.jurisdiction === selectedJurisdiction);
  }, [entries, selectedJurisdiction]);

  const emptyList = Object.entries(emptyNotices);

  return (
    <section className="card" aria-labelledby="matrix-heading">
      <div className="section-header">
        <div>
          <h2 id="matrix-heading">Jurisdiction &times; Obligation Matrix</h2>
          <p className="muted">
            Every row carries a verbatim excerpt extracted from a corpus section retrieved in this
            run.
          </p>
        </div>

        <div className="filter-group">
          <label htmlFor="matrix-jur-filter" className="sr-only">
            Filter matrix by jurisdiction
          </label>
          <select
            id="matrix-jur-filter"
            value={selectedJurisdiction}
            onChange={(e) => setSelectedJurisdiction(e.target.value)}
          >
            <option value="ALL">All jurisdictions ({entries.length})</option>
            {jurisdictions.map((code) => (
              <option key={code} value={code}>
                {code} only
              </option>
            ))}
          </select>
        </div>
      </div>

      {emptyList.length > 0 && (
        <div role="status" className="alert-warning" style={{ marginBottom: "0.75rem" }}>
          {emptyList.map(([jur, notice]) => (
            <div key={jur}>
              <strong>{jur}:</strong> {notice}
            </div>
          ))}
        </div>
      )}

      <div
        className="table-scroll"
        role="region"
        aria-label="Jurisdiction obligation matrix table"
        tabIndex={0}
      >
        <table className="data-table">
          <caption>
            Corpus-grounded obligation matrix showing jurisdiction, section ID, verbatim statutory
            quote, posture, and citation verification.
          </caption>
          <thead>
            <tr>
              <th scope="col">Jurisdiction</th>
              <th scope="col">Instrument &amp; Section</th>
              <th scope="col">Verbatim Corpus Quote &amp; Rationale</th>
              <th scope="col">Posture</th>
              <th scope="col">Citation Gate</th>
            </tr>
          </thead>
          <tbody>
            {filteredEntries.map((row) => (
              <tr key={`${row.jurisdiction}-${row.section_id}-${row.topic}`}>
                <th scope="row">
                  <span className="jur-code">{row.jurisdiction}</span>
                  <span className="jur-name">{row.jurisdiction_name}</span>
                </th>
                <td>
                  <div className="provision-title">{row.instrument}</div>
                  <div className="provision-article">{row.section_number}</div>
                  {row.citation.source_url.startsWith("http") ? (
                    <a
                      href={row.citation.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="source-link"
                    >
                      Official source ({row.section_id})
                    </a>
                  ) : (
                    <span className="pill">{row.section_id}</span>
                  )}
                </td>
                <td>
                  <blockquote className="verbatim-quote">
                    &ldquo;{row.citation.verbatim_quote}&rdquo;
                  </blockquote>
                  <p className="cell-rationale">{row.applicability_rationale}</p>
                </td>
                <td>
                  <ObligationStatusBadge status={row.status} />
                </td>
                <td>
                  <VerbatimVerifiedBadge />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
});
