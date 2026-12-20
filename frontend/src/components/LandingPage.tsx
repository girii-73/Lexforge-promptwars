"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import React, { useEffect, useState } from "react";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteNav } from "@/components/SiteNav";
import { Badge, Card, ErrorState, SkeletonGroup } from "@/components/ui";
import { ArrowRightIcon, ClockIcon } from "@/components/ui/Icons";
import { useEngineHealth } from "@/hooks/useEngineHealth";
import { fetchConfig } from "@/lib/api";
import { HEALTH_MAX_WAIT_SECONDS, TAXONOMY_TOPICS } from "@/lib/constants";
import { toFriendlyError, type FriendlyError } from "@/lib/errors";
import type { ConfigResponse } from "@/types/lexforge";

const HeroTextReveal = dynamic(
  () => import("@/components/motion/HeroTextReveal").then((m) => m.HeroTextReveal),
  { ssr: true }
);

const TopicMarquee = dynamic(
  () => import("@/components/motion/TopicMarquee").then((m) => m.TopicMarquee),
  { ssr: true }
);

const CountUpStat = dynamic(
  () => import("@/components/motion/CountUpStat").then((m) => m.CountUpStat),
  { ssr: true }
);

const HOW_STEPS = [
  {
    num: "01",
    title: "Describe the feature",
    desc: "Paste your product plan, pick a demo preset, and set regions.",
    tone: "lime" as const,
  },
  {
    num: "02",
    title: "Agents map it to the corpus",
    desc: "Parallel analysts retrieve only real sections from the active corpus.",
    tone: "cyan" as const,
  },
  {
    num: "03",
    title: "Conflicts are proven",
    desc: "Formal Clause × Clause proofs cite exact verbatim text.",
    tone: "pink" as const,
  },
  {
    num: "04",
    title: "Get a workaround & specs",
    desc: "Export versioned REQ-001+ specs and diff mid-run amendments.",
    tone: "yellow" as const,
  },
];

const FEATURES = [
  {
    title: "Verbatim citations",
    tone: "cyan" as const,
    tag: "ZERO HALLUCINATION",
    desc: "Agents emit spans only; deterministic code slices exact corpus quotes.",
  },
  {
    title: "Conflict proofs",
    tone: "pink" as const,
    tag: "ONTOLOGY LOGIC",
    desc: "Every clash lists numbered premises, derivation steps, and conclusion.",
  },
  {
    title: "Rights Guard",
    tone: "mint" as const,
    tag: "IMMUTABLE RIGHTS",
    desc: "Blocks any shortcut that weakens erasure, notice windows, or audits.",
  },
  {
    title: "Amendment re-evaluation",
    tone: "yellow" as const,
    tag: "SIMULATED DIFF",
    desc: "Inject law edits mid-run to re-evaluate only impacted requirements.",
  },
];

interface LandingPageProps {
  initialConfig?: ConfigResponse;
}

export function LandingPage({ initialConfig }: LandingPageProps) {
  const health = useEngineHealth(Boolean(initialConfig));
  const [config, setConfig] = useState<ConfigResponse | null>(initialConfig ?? null);
  const [configError, setConfigError] = useState<FriendlyError | null>(null);

  useEffect(() => {
    if (initialConfig || health.status !== "online") return;
    const controller = new AbortController();
    fetchConfig(controller.signal)
      .then((cfg) => {
        setConfig(cfg);
        setConfigError(null);
      })
      .catch((err: unknown) => {
        if ((err as { name?: string }).name === "AbortError") return;
        setConfigError(toFriendlyError(err, "config"));
      });
    return () => controller.abort();
  }, [initialConfig, health.status]);

  const wakeupPct = Math.min(
    100,
    Math.round((health.elapsedSeconds / HEALTH_MAX_WAIT_SECONDS) * 100)
  );

  return (
    <div className="page-shell">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <SiteNav engineStatus={health.status} />

      <main id="main-content" className="main-wrap" tabIndex={-1}>
        <section className="hero nb-rise" aria-label="Introduction">
          <Badge sticker>CORPUS-ONLY LAW</Badge>
          <HeroTextReveal text="Prove regulatory conflicts before you ship." />
          <p className="hero-sub">
            Map any product feature to exact statutory text, get ranked workarounds, and diff
            mid-run amendments.
          </p>
          <div className="hero-actions">
            <Link href="/analyze" className="nb-btn nb-btn-primary">
              <span>Try LexForge</span>
              <span className="nb-cta-arrow" aria-hidden="true">
                <ArrowRightIcon size={16} />
              </span>
            </Link>
            <a href="#how-it-works" className="nb-btn nb-btn-secondary">
              See how it works
            </a>
          </div>
        </section>

        <TopicMarquee topics={TAXONOMY_TOPICS} />

        <section id="how-it-works" aria-labelledby="how-heading">
          <div className="section-heading-row">
            <h2 id="how-heading">How it works</h2>
            <Badge tone="cyan">4 STEPS</Badge>
          </div>
          <div className="grid-4">
            {HOW_STEPS.map((step) => (
              <Card key={step.num} tone={step.tone} lift>
                <div className="stack-sm">
                  <span className="mono" style={{ fontWeight: 700, fontSize: "1.4rem" }}>
                    {step.num}
                  </span>
                  <h3>{step.title}</h3>
                  <p className="secondary">{step.desc}</p>
                </div>
              </Card>
            ))}
          </div>
        </section>

        <section aria-labelledby="features-heading">
          <div className="section-heading-row">
            <h2 id="features-heading">Built for legal engineering</h2>
            <Badge tone="pink">DETERMINISTIC GATES</Badge>
          </div>
          <div className="grid-2">
            {FEATURES.map((feat) => (
              <Card key={feat.title} tone={feat.tone} lift>
                <div className="stack-sm">
                  <Badge>{feat.tag}</Badge>
                  <h3>{feat.title}</h3>
                  <p className="secondary">{feat.desc}</p>
                </div>
              </Card>
            ))}
          </div>
        </section>

        <section aria-labelledby="stats-heading">
          <div className="section-heading-row">
            <h2 id="stats-heading">Live corpus stats</h2>
            {config && <Badge tone="lime">{config.corpus_source}</Badge>}
          </div>

          {health.status === "waking" && !config && (
            <Card tone="yellow" ariaLabel="Engine cold-start status">
              <div className="stack-sm">
                <div className="row-wrap">
                  <ClockIcon size={18} />
                  <strong>Waking up the analysis engine (up to 30 seconds)</strong>
                  <Badge>
                    Attempt {Math.max(1, health.attempt)} · {health.elapsedSeconds}s
                  </Badge>
                </div>
                <div
                  className="progress-track"
                  role="progressbar"
                  aria-valuenow={health.elapsedSeconds}
                  aria-valuemin={0}
                  aria-valuemax={HEALTH_MAX_WAIT_SECONDS}
                  aria-label="Engine wake-up progress"
                >
                  <div
                    className="progress-fill progress-fill-warn"
                    style={{ width: `${Math.max(12, wakeupPct)}%` }}
                  />
                </div>
                <SkeletonGroup lines={2} label="Loading live corpus metrics" />
              </div>
            </Card>
          )}

          {health.status === "offline" && health.error && !config && (
            <ErrorState error={health.error} onRetry={health.retry} retryLabel="Retry connection" />
          )}

          {configError && !config && (
            <ErrorState error={configError} onRetry={health.retry} retryLabel="Retry loading" />
          )}

          {config && (
            <div className="grid-3">
              <Card tone="surface" lift>
                <div className="stack-sm">
                  <CountUpStat value={config.corpus_section_count} />
                  <span className="mono" style={{ fontWeight: 700 }}>
                    Sections in loaded corpus
                  </span>
                </div>
              </Card>
              <Card tone="surface" lift>
                <div className="stack-sm">
                  <CountUpStat value={config.jurisdictions.length} />
                  <span className="mono" style={{ fontWeight: 700 }}>
                    Jurisdictions loaded
                  </span>
                </div>
              </Card>
              <Card tone="surface" lift>
                <div className="stack-sm">
                  <CountUpStat value={config.attributions.length} />
                  <span className="mono" style={{ fontWeight: 700 }}>
                    Verified official sources
                  </span>
                </div>
              </Card>
            </div>
          )}
        </section>
      </main>

      <SiteFooter disclaimer={config?.disclaimer} />
    </div>
  );
}
