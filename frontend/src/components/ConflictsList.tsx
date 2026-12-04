"use client";

import React, { useMemo, useState } from "react";
import { ConflictTypeBadge, SeverityBadge, VerbatimVerifiedBadge } from "@/components/StatusBadge";
import type { ClauseMatrixCell, ConflictItem, ConflictType } from "@/types/lexforge";

interface ConflictsListProps {
  conflicts: ConflictItem[];
  clauseMatrix: ClauseMatrixCell[];
}

export const ConflictsList = React.memo(function ConflictsList({
  conflicts,
  clauseMatrix,
}: ConflictsListProps) {
  const [typeFilter, setTypeFilter] = useState<"ALL" | ConflictType>("ALL");
  const [showMatrix, setShowMatrix] = useState(false);
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>(() => {
    const initial: Record<string, boolean> = {};
    if (conflicts[0]) {
      initial[conflicts[0].id] = true;
    }
    return initial;
  });

  const filtered = useMemo(() => {
    if (typeFilter === "ALL") return conflicts;
    return conflicts.filter((c) => c.conflict_type === typeFilter);
  }, [conflicts, typeFilter]);

  const toggleExpand = (id: string) => {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <section className="card" aria-labelledby="conflicts-heading">
      <div className="section-header">
        <div>
          <h2 id="conflicts-heading">
            Formal Conflict Proofs &amp; Clause Matrix ({conflicts.length})
          </h2>
          <p className="muted">
            Every conflict is proved from mutually exclusive ontology actions, numbered verbatim
            premises, and feature facts.
          </p>
        </div>

        <div className="filter-group" style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn-secondary"
            aria-expanded={showMatrix}
            aria-controls="clause-matrix-table-region"
            onClick={() => setShowMatrix((p) => !p)}
          >
            {showMatrix
              ? "Hide Clause x Clause Matrix"
              : `View Clause x Clause Matrix (${clauseMatrix.length})`}
          </button>
          <label htmlFor="conflict-type-filter" className="sr-only">
            Filter conflicts by type
          </label>
          <select
            id="conflict-type-filter"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value as "ALL" | ConflictType)}
          >
            <option value="ALL">All conflict types ({conflicts.length})</option>
            <option value="direct_contradiction">Direct Contradiction</option>
            <option value="stricter_overlap">Stricter Overlap</option>
            <option value="ambiguity_gap">Ambiguity Gap</option>
          </select>
        </div>
      </div>

      {showMatrix && (
        <div
          id="clause-matrix-table-region"
          className="table-scroll"
          role="region"
          aria-label="Clause by clause compatibility matrix"
          tabIndex={0}
          style={{ marginBottom: "1rem" }}
        >
          <table className="data-table">
            <caption>Pairwise clause compatibility and conflict proof matrix.</caption>
            <thead>
              <tr>
                <th scope="col">Clause A (Jurisdiction)</th>
                <th scope="col">Clause B (Jurisdiction)</th>
                <th scope="col">Relation</th>
                <th scope="col">Linked Proof ID</th>
              </tr>
            </thead>
            <tbody>
              {clauseMatrix.map((cell, idx) => (
                <tr key={`${cell.clause_a_id}-${cell.clause_b_id}-${idx}`}>
                  <th scope="row">
                    {cell.section_a_id} ({cell.jurisdiction_a})
                  </th>
                  <td>
                    {cell.section_b_id} ({cell.jurisdiction_b})
                  </td>
                  <td>
                    <span
                      className={`badge ${cell.relation === "conflict" ? "badge-critical" : "badge-low"}`}
                    >
                      {cell.relation}
                    </span>
                  </td>
                  <td>{cell.conflict_id ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {filtered.length === 0 ? (
        <p className="muted">No conflicts match the selected filter.</p>
      ) : (
        <div className="accordion-list">
          {filtered.map((conflict) => {
            const isExpanded = Boolean(expandedIds[conflict.id]);
            const panelId = `conflict-panel-${conflict.id}`;
            return (
              <article key={conflict.id} className="accordion-item">
                <h3 className="accordion-heading">
                  <button
                    type="button"
                    className="accordion-trigger"
                    aria-expanded={isExpanded}
                    aria-controls={panelId}
                    onClick={() => toggleExpand(conflict.id)}
                  >
                    <span className="accordion-title-block">
                      <span className="accordion-title">
                        {conflict.id}: {conflict.title}
                      </span>
                      <span className="accordion-badges">
                        <SeverityBadge severity={conflict.severity} />
                        <ConflictTypeBadge type={conflict.conflict_type} />
                        <VerbatimVerifiedBadge />
                        <span className="pill">
                          Regions: {conflict.jurisdictions.join(", ")} | Rule:{" "}
                          {conflict.ontology_rule_id}
                        </span>
                      </span>
                    </span>
                    <span className="accordion-chevron" aria-hidden="true">
                      {isExpanded ? "Hide Proof" : "Show Proof"}
                    </span>
                  </button>
                </h3>

                <div id={panelId} hidden={!isExpanded} className="accordion-panel">
                  <div className="proof-box">
                    <h4>Formal Proof — Premises</h4>
                    <ol className="citation-list">
                      {conflict.proof.premises.map((prem) => (
                        <li
                          key={`${conflict.id}-prem-${prem.premise_number}`}
                          className="citation-row"
                        >
                          <div style={{ flex: 1 }}>
                            <strong>Premise {prem.premise_number}:</strong> {prem.text}
                            {prem.verbatim_quote && (
                              <blockquote className="verbatim-quote">
                                &ldquo;{prem.verbatim_quote}&rdquo;
                              </blockquote>
                            )}
                          </div>
                          {prem.source_url && prem.source_url.startsWith("http") && (
                            <a
                              href={prem.source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="source-link"
                            >
                              {prem.section_id}
                            </a>
                          )}
                        </li>
                      ))}
                    </ol>

                    <h4>Derivation Steps</h4>
                    <ol>
                      {conflict.proof.derivation_steps.map((step, i) => (
                        <li key={`${conflict.id}-step-${i}`}>{step}</li>
                      ))}
                    </ol>

                    <p className="review-callout">
                      <strong>Conclusion:</strong> {conflict.proof.conclusion}
                    </p>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
});
