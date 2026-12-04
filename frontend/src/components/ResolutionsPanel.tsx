"use client";

import React from "react";
import { SeverityBadge } from "@/components/StatusBadge";
import type { ResolutionStrategy, StrategyType } from "@/types/lexforge";

interface ResolutionsPanelProps {
  resolutions: ResolutionStrategy[];
}

const STRATEGY_LABELS: Record<StrategyType, string> = {
  geo_fencing: "Geo-Fencing",
  strictest_common_denominator: "Strictest Common Denominator",
  regional_data_architecture: "Regional Data Architecture",
  consent_flow_variants: "Consent-Flow Variants",
  feature_flags: "Feature Flags",
  contractual_mechanisms: "Contractual Mechanisms",
};

export const ResolutionsPanel = React.memo(function ResolutionsPanel({
  resolutions,
}: ResolutionsPanelProps) {
  return (
    <section className="card" aria-labelledby="resolutions-heading">
      <div className="section-header">
        <div>
          <h2 id="resolutions-heading">Ranked Resolution Strategies</h2>
          <p className="muted">
            Actionable engineering and contractual mitigations ranked by conflict coverage and
            residual risk.
          </p>
        </div>
      </div>

      <div className="resolution-grid">
        {resolutions.map((strategy) => (
          <article key={strategy.id} className="resolution-card">
            <div className="resolution-top">
              <span className="rank-pill">Rank #{strategy.rank}</span>
              <span className="pill">{STRATEGY_LABELS[strategy.strategy_type]}</span>
              <span className="pill">Effectiveness: {strategy.effectiveness_score}/100</span>
            </div>

            <h3>{strategy.title}</h3>
            <p>{strategy.summary}</p>

            <div className="resolution-meta">
              <span>
                <strong>Effort:</strong> {strategy.engineering_effort.toUpperCase()}
              </span>
              <span className="inline-badge-wrap">
                <strong>Residual Risk:</strong>
                <SeverityBadge severity={strategy.residual_risk} />
              </span>
            </div>

            <div className="resolution-lists">
              <div>
                <h4>Implementation steps</h4>
                <ul>
                  {strategy.implementation_steps.map((step, i) => (
                    <li key={`${strategy.id}-step-${i}`}>{step}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h4>Trade-offs</h4>
                <ul>
                  {strategy.trade_offs.map((tradeoff, i) => (
                    <li key={`${strategy.id}-trade-${i}`}>{tradeoff}</li>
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
