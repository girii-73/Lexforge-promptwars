"use client";

import React from "react";
import type { ConflictType, ObligationStatus, Severity } from "@/types/lexforge";

interface SeverityBadgeProps {
  severity: Severity;
}

const SEVERITY_META: Record<Severity, { label: string; className: string }> = {
  critical: { label: "CRITICAL", className: "badge badge-critical" },
  high: { label: "HIGH", className: "badge badge-high" },
  medium: { label: "MEDIUM", className: "badge badge-medium" },
  low: { label: "LOW", className: "badge badge-low" },
};

function SeverityIcon({ severity }: { severity: Severity }) {
  if (severity === "critical") {
    return (
      <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <path
          d="M8 1.5L14.5 13.5H1.5L8 1.5Z"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />
        <path
          d="M8 6V9.5M8 11.5V12"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
      </svg>
    );
  }
  if (severity === "high") {
    return (
      <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <circle cx="8" cy="8" r="6.25" stroke="currentColor" strokeWidth="1.6" />
        <path
          d="M8 4.8V8.8M8 10.9V11.4"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
      </svg>
    );
  }
  if (severity === "medium") {
    return (
      <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <rect
          x="2.2"
          y="2.2"
          width="11.6"
          height="11.6"
          rx="2"
          stroke="currentColor"
          strokeWidth="1.6"
        />
        <path d="M5 8H11" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
    );
  }
  return (
    <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <circle cx="8" cy="8" r="6.25" stroke="currentColor" strokeWidth="1.6" />
      <path
        d="M5.4 8.2L7.2 10L10.8 6.2"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function SeverityBadge({ severity }: SeverityBadgeProps) {
  const meta = SEVERITY_META[severity];
  return (
    <span className={meta.className}>
      <SeverityIcon severity={severity} />
      <span>{meta.label}</span>
    </span>
  );
}

const CONFLICT_TYPE_META: Record<ConflictType, { label: string; className: string }> = {
  direct_contradiction: { label: "Direct Contradiction", className: "badge badge-critical" },
  stricter_overlap: { label: "Stricter Overlap", className: "badge badge-high" },
  ambiguity_gap: { label: "Ambiguity Gap", className: "badge badge-medium" },
};

export function ConflictTypeBadge({ type }: { type: ConflictType }) {
  const meta = CONFLICT_TYPE_META[type];
  return (
    <span className={meta.className}>
      <svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <path
          d="M3 5H13M3 11H13M6 2L3 5L6 8M10 8L13 11L10 14"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span>{meta.label}</span>
    </span>
  );
}

const OBLIGATION_META: Record<ObligationStatus, { label: string; className: string }> = {
  prohibited_or_high_risk: { label: "Prohibited / High Risk", className: "badge badge-critical" },
  restricted: { label: "Restricted", className: "badge badge-high" },
  conditional: { label: "Conditional", className: "badge badge-medium" },
  compliant_with_controls: { label: "Controls Required", className: "badge badge-low" },
  not_found: { label: "No Provision Found", className: "badge badge-neutral" },
};

export function ObligationStatusBadge({ status }: { status: ObligationStatus }) {
  const meta = OBLIGATION_META[status];
  return (
    <span className={meta.className}>
      <SeverityIcon
        severity={
          status === "prohibited_or_high_risk"
            ? "critical"
            : status === "restricted"
              ? "high"
              : status === "conditional"
                ? "medium"
                : "low"
        }
      />
      <span>{meta.label}</span>
    </span>
  );
}

export function VerbatimVerifiedBadge() {
  return (
    <span className="badge badge-verified">
      <svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <path
          d="M3 8.5L6.5 12L13 4.5"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span>Verbatim Corpus Citation</span>
    </span>
  );
}
