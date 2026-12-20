import React from "react";

export type BadgeTone =
  | "conflict"
  | "overlap"
  | "warning"
  | "compatible"
  | "unknown"
  | "lime"
  | "cyan"
  | "pink"
  | "neutral";

export interface BadgeProps {
  tone?: BadgeTone;
  icon?: React.ReactNode;
  sticker?: boolean;
  children: React.ReactNode;
  className?: string;
}

export function Badge({
  tone = "neutral",
  icon,
  sticker = false,
  children,
  className = "",
}: BadgeProps) {
  const base = sticker ? "nb-sticker" : "nb-badge";
  const toneClass = tone !== "neutral" && !sticker ? `nb-badge-${tone}` : "";
  return (
    <span className={[base, toneClass, className].filter(Boolean).join(" ")}>
      {icon}
      <span>{children}</span>
    </span>
  );
}
