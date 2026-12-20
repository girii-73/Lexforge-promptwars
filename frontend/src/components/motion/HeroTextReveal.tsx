"use client";

import React from "react";

interface HeroTextRevealProps {
  text: string;
  className?: string;
}

/**
 * Lightweight SplitText-style hero reveal (inspired by React Bits).
 * Keeps the full string on aria-label while marking animated word spans aria-hidden
 * so screen readers announce the heading cleanly once.
 */
export function HeroTextReveal({ text, className = "" }: HeroTextRevealProps) {
  const words = text.split(" ");
  return (
    <h1 aria-label={text} className={`hero-headline ${className}`.trim()}>
      {words.map((word, idx) => (
        <span
          key={`${word}-${idx}`}
          aria-hidden="true"
          className="hero-word"
          style={{ animationDelay: `${Math.min(idx * 45, 360)}ms` }}
        >
          {word}
        </span>
      ))}
    </h1>
  );
}
