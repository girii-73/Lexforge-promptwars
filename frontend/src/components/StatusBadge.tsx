"use client";

import React from "react";
import { Badge, type BadgeTone } from "@/components/ui/Badge";
import {
  AlertCircleIcon,
  AlertTriangleIcon,
  ArrowLeftRightIcon,
  CheckCircleIcon,
  ClockIcon,
  HelpCircleIcon,
  MinusCircleIcon,
  ShieldCheckIcon,
  WifiIcon,
  WifiOffIcon,
} from "@/components/ui/Icons";
import type { EngineStatus } from "@/hooks/useEngineHealth";
import type { ConflictType, ObligationStatus, Severity } from "@/types/lexforge";

const SEVERITY_META: Record<Severity, { label: string; tone: BadgeTone }> = {
  critical: { label: "CRITICAL", tone: "conflict" },
  high: { label: "HIGH", tone: "overlap" },
  medium: { label: "MEDIUM", tone: "warning" },
  low: { label: "LOW", tone: "compatible" },
};

function SeverityIcon({ severity }: { severity: Severity }) {
  if (severity === "critical") return <AlertTriangleIcon size={13} />;
  if (severity === "high") return <AlertCircleIcon size={13} />;
  if (severity === "medium") return <MinusCircleIcon size={13} />;
  return <CheckCircleIcon size={13} />;
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  const meta = SEVERITY_META[severity];
  return (
    <Badge tone={meta.tone} icon={<SeverityIcon severity={severity} />}>
      {meta.label}
    </Badge>
  );
}

const CONFLICT_TYPE_META: Record<ConflictType, { label: string; tone: BadgeTone }> = {
  direct_contradiction: { label: "Direct Contradiction", tone: "conflict" },
  stricter_overlap: { label: "Stricter Overlap", tone: "overlap" },
  ambiguity_gap: { label: "Ambiguity Gap", tone: "warning" },
};

export function ConflictTypeBadge({ type }: { type: ConflictType }) {
  const meta = CONFLICT_TYPE_META[type];
  return (
    <Badge tone={meta.tone} icon={<ArrowLeftRightIcon size={13} />}>
      {meta.label}
    </Badge>
  );
}

const OBLIGATION_META: Record<
  ObligationStatus,
  { label: string; tone: BadgeTone; icon: React.ReactNode }
> = {
  prohibited_or_high_risk: {
    label: "Prohibited / High Risk",
    tone: "conflict",
    icon: <AlertTriangleIcon size={13} />,
  },
  restricted: {
    label: "Restricted",
    tone: "overlap",
    icon: <AlertCircleIcon size={13} />,
  },
  conditional: {
    label: "Conditional",
    tone: "warning",
    icon: <MinusCircleIcon size={13} />,
  },
  compliant_with_controls: {
    label: "Controls Required",
    tone: "compatible",
    icon: <CheckCircleIcon size={13} />,
  },
  not_found: {
    label: "No Provision Found",
    tone: "unknown",
    icon: <HelpCircleIcon size={13} />,
  },
};

export function ObligationStatusBadge({ status }: { status: ObligationStatus }) {
  const meta = OBLIGATION_META[status];
  return (
    <Badge tone={meta.tone} icon={meta.icon}>
      {meta.label}
    </Badge>
  );
}

export function MatrixRelationBadge({
  relation,
}: {
  relation: "conflict" | "compatible" | "not_applicable" | "unknown";
}) {
  if (relation === "conflict") {
    return (
      <Badge tone="conflict" icon={<AlertTriangleIcon size={13} />}>
        Conflict
      </Badge>
    );
  }
  if (relation === "compatible") {
    return (
      <Badge tone="compatible" icon={<CheckCircleIcon size={13} />}>
        Compatible
      </Badge>
    );
  }
  if (relation === "not_applicable") {
    return (
      <Badge tone="unknown" icon={<MinusCircleIcon size={13} />}>
        Not applicable
      </Badge>
    );
  }
  return (
    <Badge tone="unknown" icon={<HelpCircleIcon size={13} />}>
      Unknown
    </Badge>
  );
}

export function VerbatimVerifiedBadge() {
  return (
    <Badge tone="compatible" icon={<ShieldCheckIcon size={13} />}>
      Verbatim Verified
    </Badge>
  );
}

export function EngineStatusPill({ status }: { status: EngineStatus }) {
  if (status === "online") {
    return (
      <Badge tone="compatible" icon={<WifiIcon size={13} />}>
        Online
      </Badge>
    );
  }
  if (status === "waking") {
    return (
      <Badge tone="warning" icon={<ClockIcon size={13} />}>
        Waking up
      </Badge>
    );
  }
  return (
    <Badge tone="conflict" icon={<WifiOffIcon size={13} />}>
      Offline
    </Badge>
  );
}
