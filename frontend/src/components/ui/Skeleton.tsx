import React from "react";

export interface SkeletonProps {
  height?: string;
  width?: string;
}

export function Skeleton({ height = "1.1rem", width = "100%" }: SkeletonProps) {
  return <span className="nb-skeleton" style={{ height, width }} aria-hidden="true" />;
}

export function SkeletonGroup({
  lines = 3,
  label = "Loading content",
}: {
  lines?: number;
  label?: string;
}) {
  return (
    <div className="nb-skeleton-stack" role="status" aria-busy="true" aria-label={label}>
      {Array.from({ length: lines }).map((_, idx) => (
        <Skeleton
          key={`sk-${idx}`}
          height={idx === 0 ? "1.6rem" : "1rem"}
          width={idx === lines - 1 ? "64%" : "100%"}
        />
      ))}
    </div>
  );
}
