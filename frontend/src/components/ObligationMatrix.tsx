"use client";

import React, { useMemo, useState } from "react";
import { ObligationStatusBadge, VerificationBadge } from "@/components/StatusBadge";
import type { ObligationMatrixEntry } from "@/types/lexforge";

interface ObligationMatrixProps {
  entries: ObligationMatrixEntry[];
  jurisdictions: string[];
}

export const ObligationMatrix = React.memo(function ObligationMatrix({
  entries,
  jurisdictions,
}: ObligationMatrixProps) {
  const [selectedJurisdiction, setSelectedJurisdiction] = useState<string>("ALL");

  const filteredEntries = useMemo(() => {
    if (selectedJurisdiction === "ALL") return entries;
    return entries.filter((entry) => entry.jurisdiction === selectedJurisdiction);
  }, [entries, selectedJurisdiction]);

  return (
    <section className="card" aria-labelledby="matrix-heading">
      <div className="section-header">
        <div>
          <h2 id="matrix-heading">Jurisdiction &times; Obligation Matrix</h2>
          <p className="muted">
            Statutory provisions mapped by parallel Jurisdiction Analysts and Sector Specialist.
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

      <div
        className="table-scroll"
        role="region"
        aria-label="Jurisdiction obligation matrix table"
        tabIndex={0}
      >
        <table className="data-table">
          <caption>
            Regulatory obligation matrix showing jurisdiction, provision, compliance posture, and
            source verification status.
          </caption>
          <thead>
            <tr>
              <th scope="col">Jurisdiction</th>
              <th scope="col">Instrument &amp; Article</th>
              <th scope="col">Obligation &amp; Rationale</th>
              <th scope="col">Posture</th>
              <th scope="col">Verification</th>
            </tr>
          </thead>
          <tbody>
            {filteredEntries.map((row) => (
              <tr key={`${row.jurisdiction}-${row.provision_id}`}>
                <th scope="row">
                  <span className="jur-code">{row.jurisdiction}</span>
                  <span className="jur-name">{row.jurisdiction_name}</span>
                </th>
                <td>
                  <div className="provision-title">{row.instrument}</div>
                  <div className="provision-article">{row.article_section}</div>
                  <a
                    href={row.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="source-link"
                  >
                    Official source ({row.provision_id})
                  </a>
                </td>
                <td>
                  <p className="cell-text">{row.obligation_summary}</p>
                  <p className="cell-rationale">{row.applicability_rationale}</p>
                </td>
                <td>
                  <ObligationStatusBadge status={row.status} />
                </td>
                <td>
                  <VerificationBadge verified={row.verified} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
});
