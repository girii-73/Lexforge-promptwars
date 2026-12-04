"use client";

import React, { useMemo, useState } from "react";
import { ConflictTypeBadge, SeverityBadge, VerificationBadge } from "@/components/StatusBadge";
import type { ConflictItem, ConflictType } from "@/types/lexforge";

interface ConflictsListProps {
  conflicts: ConflictItem[];
}

export const ConflictsList = React.memo(function ConflictsList({ conflicts }: ConflictsListProps) {
  const [typeFilter, setTypeFilter] = useState<"ALL" | ConflictType>("ALL");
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
            Detected Cross-Jurisdictional Conflicts ({conflicts.length})
          </h2>
          <p className="muted">
            Pairwise legal tensions audited by the Verifier/Critic against grounded corpus
            citations.
          </p>
        </div>

        <div className="filter-group">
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
                      <span className="accordion-title">{conflict.title}</span>
                      <span className="accordion-badges">
                        <SeverityBadge severity={conflict.severity} />
                        <ConflictTypeBadge type={conflict.conflict_type} />
                        <VerificationBadge verified={!conflict.needs_human_legal_review} />
                        <span className="pill">
                          Regions: {conflict.jurisdictions.join(", ")} | Confidence:{" "}
                          {Math.round(conflict.confidence * 100)}%
                        </span>
                      </span>
                    </span>
                    <span className="accordion-chevron" aria-hidden="true">
                      {isExpanded ? "Hide" : "Details"}
                    </span>
                  </button>
                </h3>

                <div id={panelId} hidden={!isExpanded} className="accordion-panel">
                  <p>
                    <strong>Impact summary:</strong> {conflict.summary}
                  </p>
                  <p>
                    <strong>Legal mechanism:</strong> {conflict.mechanism}
                  </p>
                  {conflict.review_reason && (
                    <p className="review-callout">
                      <strong>Human legal review note:</strong> {conflict.review_reason}
                    </p>
                  )}

                  <div className="citations-block">
                    <h4>Grounded Statutory Citations ({conflict.citations.length})</h4>
                    <ul className="citation-list">
                      {conflict.citations.map((cite) => (
                        <li key={`${conflict.id}-${cite.provision_id}`} className="citation-row">
                          <div>
                            <strong>[{cite.jurisdiction}]</strong> {cite.instrument} —{" "}
                            <span>{cite.article_section}</span>{" "}
                            <a
                              href={cite.source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="source-link"
                            >
                              Source ({cite.provision_id})
                            </a>
                          </div>
                          <VerificationBadge verified={cite.verified} />
                        </li>
                      ))}
                    </ul>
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
