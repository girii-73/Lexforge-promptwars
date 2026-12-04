"use client";

import React from "react";
import { SeverityBadge } from "@/components/StatusBadge";
import type { RiskBreakdown } from "@/types/lexforge";

interface RiskBreakdownPanelProps {
  risk: RiskBreakdown;
}

export function RiskBreakdownPanel({ risk }: RiskBreakdownPanelProps) {
  return (
    <section className="card" aria-labelledby="risk-heading">
      <div className="section-header">
        <div>
          <h2 id="risk-heading">Explainable Risk Score</h2>
          <p className="muted">{risk.formula_summary}</p>
        </div>
        <div className="risk-score-box">
          <span
            className="risk-score-value"
            aria-label={`Overall risk score ${risk.overall_score} out of 100`}
          >
            {risk.overall_score}
            <small>/100</small>
          </span>
          <SeverityBadge severity={risk.risk_level} />
        </div>
      </div>

      <ul className="risk-factors">
        {risk.components.map((comp) => {
          const pct = Math.min(100, Math.round((comp.points / comp.max_points) * 100));
          return (
            <li key={comp.factor} className="risk-factor-row">
              <div className="risk-factor-header">
                <strong>{comp.factor}</strong>
                <span>
                  {comp.points} / {comp.max_points} pts
                </span>
              </div>
              <div
                className="progress-track"
                role="progressbar"
                aria-valuenow={comp.points}
                aria-valuemin={0}
                aria-valuemax={comp.max_points}
                aria-label={`${comp.factor} score ${comp.points} out of ${comp.max_points}`}
              >
                <div className="progress-fill" style={{ width: `${pct}%` }} />
              </div>
              <p className="field-hint">{comp.explanation}</p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
