import React from "react";

export type CardTone = "surface" | "paper" | "lime" | "yellow" | "pink" | "cyan" | "mint";

export interface CardProps {
  id?: string;
  tone?: CardTone;
  lift?: boolean;
  flat?: boolean;
  ariaLabelledBy?: string;
  ariaLabel?: string;
  className?: string;
  children: React.ReactNode;
}

export function Card({
  id,
  tone = "surface",
  lift = false,
  flat = false,
  ariaLabelledBy,
  ariaLabel,
  className = "",
  children,
}: CardProps) {
  const classes = [
    "nb-card",
    tone !== "surface" ? `nb-card-${tone}` : "",
    lift ? "nb-card-lift" : "",
    flat ? "nb-card-flat" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <section id={id} aria-labelledby={ariaLabelledBy} aria-label={ariaLabel} className={classes}>
      {children}
    </section>
  );
}
