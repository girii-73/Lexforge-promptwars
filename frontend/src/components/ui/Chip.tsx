import React from "react";
import { CheckIcon } from "@/components/ui/Icons";

export interface ChipProps {
  selected?: boolean;
  meta?: string;
  onClick?: () => void;
  disabled?: boolean;
  children: React.ReactNode;
  className?: string;
}

export function Chip({
  selected = false,
  meta,
  onClick,
  disabled = false,
  children,
  className = "",
}: ChipProps) {
  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        disabled={disabled}
        aria-pressed={selected}
        className={["nb-chip", "nb-chip-interactive", selected ? "nb-chip-selected" : "", className]
          .filter(Boolean)
          .join(" ")}
      >
        {selected && <CheckIcon size={13} />}
        <span>{children}</span>
        {meta && <span className="mono">{meta}</span>}
      </button>
    );
  }

  return (
    <span className={["nb-chip", "nb-chip-static", className].filter(Boolean).join(" ")}>
      <span>{children}</span>
      {meta && <span className="mono">{meta}</span>}
    </span>
  );
}
