"use client";

import React, { useEffect, useState } from "react";

interface CountUpStatProps {
  value: number;
  durationMs?: number;
}

/**
 * Lightweight CountUp animation (inspired by React Bits CountUp).
 * Falls back immediately to the target number under prefers-reduced-motion.
 */
export function CountUpStat({ value, durationMs = 650 }: CountUpStatProps) {
  const [display, setDisplay] = useState<number>(value);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced || value <= 0) {
      return;
    }

    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(Math.round(value * eased));
      if (progress < 1) {
        frame = window.requestAnimationFrame(tick);
      }
    };
    frame = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(frame);
  }, [value, durationMs]);

  return (
    <span className="stat-value" aria-label={String(value)}>
      {display}
    </span>
  );
}
