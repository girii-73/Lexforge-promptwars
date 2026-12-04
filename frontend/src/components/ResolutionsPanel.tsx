"use client";

import React from "react";
import { SeverityBadge, VerbatimVerifiedBadge } from "@/components/StatusBadge";
import type { WorkaroundProposal } from "@/types/lexforge";

interface ResolutionsPanelProps {
  workarounds: WorkaroundProposal[];
}

export const ResolutionsPanel = React.memo(function ResolutionsPanel({
  workarounds,
}: ResolutionsPanelProps) {
  return (
    <section className="card" aria-labelledby="resolutions-heading">
      <div className="section-header">
        <div>
          <h2 id="resolutions-heading">Legally Defensible Technical Workarounds</h2>
          <p className="muted">
            Ranked engineering workarounds grounded in corpus citations and gated by Rights Guard
            (never weakening mandatory rights).
          </p>
        </div>
      </div>

      <div className="resolution-grid">
        {workarounds.map((wk) => (
          <article key={wk.id} className="resolution-card">
            <div className="resolution-top">
              <span className="rank-pill">Rank #{wk.rank}</span>
              <span className="pill">{wk.strategy_kind}</span>
              {wk.status === "irreducible_conflict" ? (
                <span className="badge badge-critical">Irreducible Conflict</span>
              ) : (
                <VerbatimVerifiedBadge />
              )}
              <span className="pill">Effectiveness: {wk.effectiveness_score}/100</span>
            </div>

            <h3>{wk.title}</h3>
            <p>{wk.summary}</p>

            <div className="resolution-meta">
              <span>
                <strong>Effort:</strong> {wk.engineering_effort.toUpperCase()}
              </span>
              <span className="inline-badge-wrap">
                <strong>Residual Risk:</strong>
                <SeverityBadge severity={wk.residual_risk} />
              </span>
            </div>

            {wk.citations.length > 0 && (
              <div>
                <h4>Supporting Corpus Citations</h4>
                <ul className="citation-list">
                  {wk.citations.map((cite) => (
                    <li key={`${wk.id}-${cite.section_id}`} className="citation-row">
                      <div>
                        <strong>
                          [{cite.jurisdiction}] {cite.section_id}:
                        </strong>{" "}
                        <span>&ldquo;{cite.verbatim_quote.slice(0, 180)}...&rdquo;</span>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="resolution-lists">
              {wk.implementation_steps.length > 0 && (
                <div>
                  <h4>Implementation steps</h4>
                  <ul>
                    {wk.implementation_steps.map((step, i) => (
                      <li key={`${wk.id}-step-${i}`}>{step}</li>
                    ))}
                  </ul>
                </div>
              )}
              <div>
                <h4>Trade-offs</h4>
                <ul>
                  {wk.trade_offs.map((tradeoff, i) => (
                    <li key={`${wk.id}-trade-${i}`}>{tradeoff}</li>
                  ))}
                </ul>
              </div>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
});
