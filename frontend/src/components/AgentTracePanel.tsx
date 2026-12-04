"use client";

import React from "react";
import type { AgentTraceEvent } from "@/types/lexforge";

interface AgentTracePanelProps {
  events: AgentTraceEvent[];
  isAnalyzing: boolean;
  cacheHit?: boolean;
  providerUsed?: string;
}

const TRACE_STATUS_LABELS: Record<AgentTraceEvent["status"], string> = {
  started: "Running",
  completed: "Completed",
  degraded: "Degraded Fallback",
  failed: "Failed",
  skipped: "Skipped",
};

export function AgentTracePanel({
  events,
  isAnalyzing,
  cacheHit,
  providerUsed,
}: AgentTracePanelProps) {
  const latest = events[events.length - 1];

  return (
    <section className="card" aria-labelledby="trace-heading">
      <div className="section-header">
        <div>
          <h2 id="trace-heading">Multi-Agent Execution Trace</h2>
          <p className="muted">
            Live SSE pipeline telemetry across orchestrator, parallel analysts, critic, and
            composer.
          </p>
        </div>
        <div className="trace-meta">
          {providerUsed && <span className="pill">Provider: {providerUsed}</span>}
          {cacheHit && <span className="pill">LRU Cache Hit</span>}
        </div>
      </div>

      <div aria-live="polite" aria-atomic="true" className="live-status-bar">
        <strong>Pipeline status: </strong>
        {isAnalyzing
          ? latest
            ? `${latest.agent_name} — ${latest.message}`
            : "Initializing orchestrator..."
          : events.length > 0
            ? `Completed in ${events.length} trace step(s).`
            : "Ready to run analysis."}
      </div>

      {events.length > 0 && (
        <ol className="trace-list">
          {events.map((ev, index) => (
            <li key={`${ev.step}-${ev.agent_name}-${ev.status}-${index}`} className="trace-item">
              <div className="trace-item-top">
                <span className="trace-agent">{ev.agent_name}</span>
                <span className={`trace-status trace-status-${ev.status}`}>
                  {TRACE_STATUS_LABELS[ev.status]}
                </span>
                <span className="trace-duration">{ev.duration_ms.toFixed(1)} ms</span>
              </div>
              <p className="trace-message">{ev.message}</p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
