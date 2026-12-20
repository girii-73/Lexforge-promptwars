"use client";

import React from "react";
import { Badge, type BadgeTone, SkeletonGroup } from "@/components/ui";
import {
  AlertCircleIcon,
  AlertTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  MinusCircleIcon,
} from "@/components/ui/Icons";
import type { AgentTraceEvent } from "@/types/lexforge";

interface AgentTimelineProps {
  events: AgentTraceEvent[];
  isAnalyzing: boolean;
  providerUsed?: string;
  cacheHit?: boolean;
}

const META: Record<
  AgentTraceEvent["status"],
  { label: string; tone: BadgeTone; dot: string; icon: React.ReactNode }
> = {
  started: {
    label: "Running",
    tone: "lime",
    dot: "timeline-dot-run",
    icon: <ClockIcon size={13} />,
  },
  completed: {
    label: "Done",
    tone: "compatible",
    dot: "timeline-dot-done",
    icon: <CheckCircleIcon size={13} />,
  },
  degraded: {
    label: "Degraded",
    tone: "warning",
    dot: "timeline-dot-run",
    icon: <AlertTriangleIcon size={13} />,
  },
  failed: {
    label: "Failed",
    tone: "conflict",
    dot: "timeline-dot-fail",
    icon: <AlertCircleIcon size={13} />,
  },
  skipped: {
    label: "Waiting",
    tone: "unknown",
    dot: "",
    icon: <MinusCircleIcon size={13} />,
  },
};

export function AgentTimeline({ events, isAnalyzing, providerUsed, cacheHit }: AgentTimelineProps) {
  const collapsed: AgentTraceEvent[] = [];
  const indexByKey = new Map<string, number>();
  for (const ev of events) {
    const key = `${ev.step}:${ev.agent_name}`;
    const idx = indexByKey.get(key);
    if (idx === undefined) {
      indexByKey.set(key, collapsed.length);
      collapsed.push(ev);
    } else {
      collapsed[idx] = ev;
    }
  }

  const latest = events[events.length - 1];

  return (
    <div className="stack-sm">
      <div className="row-wrap" aria-live="polite" aria-atomic="true">
        <Badge tone={isAnalyzing ? "warning" : "compatible"}>
          {isAnalyzing
            ? latest
              ? `Running: ${latest.agent_name}`
              : "Initializing orchestrator…"
            : `Completed ${collapsed.length} step(s)`}
        </Badge>
        {providerUsed && <Badge tone="cyan">Engine: {providerUsed}</Badge>}
        {cacheHit && <Badge tone="lime">Cache hit</Badge>}
      </div>

      {collapsed.length === 0 && isAnalyzing ? (
        <SkeletonGroup lines={3} label="Waiting for agent execution events" />
      ) : (
        <ol className="timeline">
          {collapsed.map((ev) => {
            const m = META[ev.status];
            return (
              <li key={`${ev.step}-${ev.agent_name}`} className="timeline-item">
                <div className="timeline-rail" aria-hidden="true">
                  <span className={`timeline-dot ${m.dot}`}>{m.icon}</span>
                  <span className="timeline-line" />
                </div>
                <div className="stack-sm" style={{ gap: "0.2rem" }}>
                  <div className="row-wrap">
                    <strong>{ev.agent_name}</strong>
                    <Badge tone={m.tone} icon={m.icon}>
                      {m.label}
                    </Badge>
                    <span className="mono muted">{ev.duration_ms.toFixed(1)} ms</span>
                  </div>
                  <p className="muted clamp-1">{ev.message}</p>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
