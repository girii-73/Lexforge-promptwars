"use client";

import dynamic from "next/dynamic";
import React, { useCallback, useEffect, useState } from "react";
import { ConflictsList } from "@/components/ConflictsList";
import { FeatureForm } from "@/components/FeatureForm";
import { FeatureProfileCard } from "@/components/FeatureProfileCard";
import { ObligationMatrix } from "@/components/ObligationMatrix";
import { ResolutionsPanel } from "@/components/ResolutionsPanel";
import { ThemeToggle } from "@/components/ThemeToggle";
import { fetchConfig, streamAnalysis } from "@/lib/api";
import type {
  AgentTraceEvent,
  AnalysisReport,
  AnalysisRequest,
  ConfigResponse,
} from "@/types/lexforge";

const AgentTracePanel = dynamic(
  () => import("@/components/AgentTracePanel").then((m) => m.AgentTracePanel),
  { ssr: true }
);

const RiskBreakdownPanel = dynamic(
  () => import("@/components/RiskBreakdownPanel").then((m) => m.RiskBreakdownPanel),
  { ssr: true }
);

const ReportExportBar = dynamic(
  () => import("@/components/ReportExportBar").then((m) => m.ReportExportBar),
  { ssr: true }
);

const FALLBACK_CONFIG: ConfigResponse = {
  jurisdictions: [
    {
      code: "EU",
      name: "European Union",
      region: "Europe (EEA)",
      regulator: "EDPB / European Commission / AI Office",
      data_file: "eu.json",
      default_enabled: true,
    },
    {
      code: "US",
      name: "United States (Federal & California)",
      region: "North America",
      regulator: "FTC / FinCEN / HHS OCR / CPPA",
      data_file: "us.json",
      default_enabled: true,
    },
    {
      code: "IN",
      name: "India",
      region: "South Asia",
      regulator: "Data Protection Board / CERT-In / RBI",
      data_file: "in.json",
      default_enabled: true,
    },
    {
      code: "UK",
      name: "United Kingdom",
      region: "Europe (UK)",
      regulator: "ICO / Ofcom / FCA",
      data_file: "uk.json",
      default_enabled: true,
    },
    {
      code: "CN",
      name: "China",
      region: "East Asia",
      regulator: "CAC / PBOC",
      data_file: "cn.json",
      default_enabled: true,
    },
  ],
  sectors: [
    { value: "ai", label: "Artificial Intelligence & Automation" },
    { value: "fintech", label: "FinTech & Payments" },
    { value: "health", label: "Health & Wellness" },
    { value: "edtech", label: "EdTech & Education" },
    { value: "telecom", label: "Telecom & Voice Communications" },
    { value: "general", label: "General Consumer SaaS" },
  ],
  presets: [
    {
      id: "preset-voice-support-ai",
      title: "Demo: AI Voice Support & Emotion Assistant (13+)",
      description: "Global voice support with emotion inference, 5-year retention, and 13+ users.",
      feature_description:
        "AI-powered customer support assistant that records voice calls, detects customer emotion, stores transcripts for 5 years, shares data with a US analytics vendor, and is available to users aged 13+ in the EU, California, India, UK, and China.",
      jurisdictions: ["EU", "US", "IN", "UK", "CN"],
      sector: "ai",
    },
  ],
  max_feature_chars: 4000,
  provider_mode: "mock",
};

interface LexForgeAppProps {
  initialConfig?: ConfigResponse;
}

export function LexForgeApp({ initialConfig }: LexForgeAppProps) {
  const [config, setConfig] = useState<ConfigResponse>(initialConfig ?? FALLBACK_CONFIG);
  const [configError, setConfigError] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [traceEvents, setTraceEvents] = useState<AgentTraceEvent[]>([]);
  const [report, setReport] = useState<AnalysisReport | null>(null);

  useEffect(() => {
    if (initialConfig) return;
    const controller = new AbortController();
    fetchConfig(controller.signal)
      .then((cfg) => {
        setConfig(cfg);
        setConfigError(null);
      })
      .catch((err: unknown) => {
        if ((err as { name?: string }).name === "AbortError") return;
        setConfigError("Backend configuration unavailable; displaying default offline schema.");
      });
    return () => controller.abort();
  }, [initialConfig]);

  const handleAnalyze = useCallback(async (request: AnalysisRequest) => {
    setIsAnalyzing(true);
    setAnalysisError(null);
    setTraceEvents([]);
    setReport(null);

    try {
      const completed = await streamAnalysis(request, (event) => {
        setTraceEvents((prev) => [...prev, event]);
      });
      setReport(completed);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to complete regulatory analysis.";
      setAnalysisError(msg);
    } finally {
      setIsAnalyzing(false);
    }
  }, []);

  return (
    <div className="page-shell">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="site-header">
        <div className="header-inner">
          <div>
            <div className="brand-row">
              <span className="brand-mark" aria-hidden="true">
                LF
              </span>
              <h1>LexForge</h1>
            </div>
            <p className="brand-subtitle">
              Multi-Agent Cross-Jurisdictional Regulatory Conflict Resolver
            </p>
          </div>
          <nav aria-label="Workspace controls" className="header-actions">
            <span className="pill">Engine mode: {config.provider_mode}</span>
            <ThemeToggle />
          </nav>
        </div>
      </header>

      <main id="main-content" className="main-container" tabIndex={-1}>
        <aside className="disclaimer-banner" aria-label="Legal disclaimer">
          <strong>Informational engineering tool — NOT legal advice.</strong> LexForge maps proposed
          product features against seeded regulatory provisions. Any low-confidence or unverified
          statutory items are explicitly flagged as <em>&ldquo;Needs human legal review&rdquo;</em>.
        </aside>

        {configError && (
          <div role="status" className="alert-warning">
            {configError}
          </div>
        )}

        <FeatureForm
          jurisdictions={config.jurisdictions}
          sectors={config.sectors}
          presets={config.presets}
          maxFeatureChars={config.max_feature_chars}
          isAnalyzing={isAnalyzing}
          onSubmit={handleAnalyze}
        />

        {analysisError && (
          <div role="alert" className="alert-error">
            <strong>Analysis error:</strong> {analysisError}
          </div>
        )}

        {(isAnalyzing || traceEvents.length > 0) && (
          <AgentTracePanel
            events={traceEvents}
            isAnalyzing={isAnalyzing}
            cacheHit={report?.cache_hit}
            providerUsed={report?.provider_used}
          />
        )}

        {report && (
          <div className="results-stack" aria-label="Analysis results">
            {report.human_review_required && (
              <div role="status" className="alert-warning">
                <strong>Human legal review required:</strong> {report.unverified_count} cited
                provision item(s) or scope boundaries require counsel verification prior to
                deployment.
              </div>
            )}

            <div className="summary-two-col">
              <RiskBreakdownPanel risk={report.risk_breakdown} />
              <FeatureProfileCard profile={report.feature_profile} />
            </div>

            <ReportExportBar report={report} />

            <ConflictsList conflicts={report.conflicts} />

            <ObligationMatrix entries={report.matrix} jurisdictions={report.jurisdictions} />

            <ResolutionsPanel resolutions={report.resolutions} />
          </div>
        )}
      </main>

      <footer className="site-footer">
        <p>
          LexForge — Informational regulatory mapping only; not legal advice. Built with
          deterministic rules + grounded verification.
        </p>
      </footer>
    </div>
  );
}
