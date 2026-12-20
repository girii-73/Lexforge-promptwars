"use client";

import React, { useState, useSyncExternalStore } from "react";
import { Button } from "@/components/ui/Button";
import { PauseIcon, PlayIcon } from "@/components/ui/Icons";

interface TopicMarqueeProps {
  topics: ReadonlyArray<string>;
}

const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

function subscribeReducedMotion(onChange: () => void): () => void {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return () => {};
  }
  const mql = window.matchMedia(REDUCED_MOTION_QUERY);
  mql.addEventListener("change", onChange);
  return () => mql.removeEventListener("change", onChange);
}

function getReducedMotionSnapshot(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}

/**
 * Accessible horizontal topic marquee using generic labels from taxonomy.json.
 * Splits a fixed control cap from the clipped marquee viewport, pauses on hover,
 * focus-within, and button toggle, and renders statically under prefers-reduced-motion.
 */
export function TopicMarquee({ topics }: TopicMarqueeProps) {
  const [paused, setPaused] = useState(false);
  const reducedMotion = useSyncExternalStore(
    subscribeReducedMotion,
    getReducedMotionSnapshot,
    () => false
  );

  const classes = [
    "marquee-wrap",
    paused ? "marquee-paused" : "",
    reducedMotion ? "marquee-static" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <section
      aria-label="Covered compliance topic categories"
      className={classes}
      data-reduced-motion={reducedMotion ? "true" : "false"}
    >
      <div className="marquee-control">
        <Button
          variant="secondary"
          size="sm"
          className="marquee-toggle-btn"
          aria-pressed={paused}
          onClick={() => setPaused((p) => !p)}
        >
          {paused ? <PlayIcon size={13} /> : <PauseIcon size={13} />}
          <span>{paused ? "Play" : "Pause"}</span>
        </Button>
      </div>
      <div className="marquee-viewport">
        <div className="marquee-clip">
          <div className="marquee-track">
            <div className="marquee-group">
              {topics.map((topic) => (
                <span key={`a-${topic}`} className="marquee-item">
                  <span>{topic}</span>
                  <span aria-hidden="true">/</span>
                </span>
              ))}
            </div>
            {!reducedMotion && (
              <div className="marquee-group marquee-group-clone" aria-hidden="true">
                {topics.map((topic) => (
                  <span key={`b-${topic}`} className="marquee-item">
                    <span>{topic}</span>
                    <span>/</span>
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
