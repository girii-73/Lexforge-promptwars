"use client";

import dynamic from "next/dynamic";
import React, { useCallback, useEffect, useState } from "react";
import { AmendmentPanel } from "@/components/AmendmentPanel";
import { CitationAuditPanel } from "@/components/CitationAuditPanel";
import { ConflictsList } from "@/components/ConflictsList";
import { FeatureForm } from "@/components/FeatureForm";
import { FeatureProfileCard } from "@/components/FeatureProfileCard";
import { LoadCorpusPanel } from "@/components/LoadCorpusPanel";
import { ObligationMatrix } from "@/components/ObligationMatrix";
import { ResolutionsPanel } from "@/components/ResolutionsPanel";
import { SpecAndArchitecturePanel } from "@/components/SpecAndArchitecturePanel";
import { ThemeToggle } from "@/components/ThemeToggle";
import { fetchConfig, MANDATORY_DISCLAIMER, streamAnalysis, submitAmendment } from "@/lib/api";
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

interface LexForgeAppProps {
  initialConfig?: ConfigResponse;
}

export function LexForgeApp({ initialConfig }: LexForgeAppProps) {
  const [config, setConfig] = useState<ConfigResponse | null>(initialConfig ?? null);
  const [configError, setConfigError] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [traceEvents, setTraceEvents] = useState<AgentTraceEvent[]>([]);
  const [midRunEvents, setMidRunEvents] = useState<Array<{ event: string; summary: string }>>([]);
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
        setConfigError(
          err instanceof Error
            ? err.message
            : "Backend corpus unavailable. Start the API or verify CORPUS_DIR."
        );
      });
    return () => controller.abort();
  }, [initialConfig]);

  const handleAnalyze = useCallback(
    async (request: AnalysisRequest, withMidRunAmendment: boolean) => {
      setIsAnalyzing(true);
      setAnalysisError(null);
      setTraceEvents([]);
      setMidRunEvents([]);
      setReport(null);

      const plannedRunId = `RUN-${Date.now().toString(36).toUpperCase()}`;
      setActiveRunId(plannedRunId);
      let midRunSent = false;

      try {
        const completed = await streamAnalysis(
          request,
          {
            onRunStarted: (rid) => {
              setActiveRunId(rid);
              const preset = config?.amendment_presets[0];
              if (withMidRunAmendment && preset && !midRunSent) {
                midRunSent = true;
                void submitAmendment({
                  runId: rid,
                  amendment: {
                    id: preset.id,
                    target_section_id: preset.target_section_id,
                    operation: preset.operation,
                    new_text: preset.new_text,
                    label: preset.label,
                  },
                });
              }
            },
            onTrace: (event) => {
              setTraceEvents((prev) => [...prev, event]);
            },
            onAmendmentEvent: (eventName, payload) => {
              setMidRunEvents((prev) => [
                ...prev,
                { event: eventName, summary: JSON.stringify(payload).slice(0, 220) },
              ]);
            },
          },
          {
            runId: plannedRunId,
            checkpointDelay: withMidRunAmendment ? 0.6 : 0,
          }
        );
        setReport(completed);
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : "Failed to complete regulatory analysis.";
        setAnalysisError(msg);
      } finally {
        setIsAnalyzing(false);
        setActiveRunId(null);
      }
    },
    [config]
  );

  const handleCorpusUpdated = useCallback((nextConfig: ConfigResponse) => {
    setConfig(nextConfig);
    setReport(null);
    setTraceEvents([]);
    setMidRunEvents([]);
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
              Corpus-Grounded Multi-Agent Legal-Engineering Conflict Resolver
            </p>
          </div>
          <nav aria-label="Workspace controls" className="header-actions">
            {config && <span className="pill">Corpus: {config.corpus_source}</span>}
            {config && <span className="pill">Engine: {config.provider_mode}</span>}
            <ThemeToggle />
          </nav>
        </div>
      </header>

      <main id="main-content" className="main-container" tabIndex={-1}>
        <aside className="disclaimer-banner" aria-label="Mandatory disclaimer">
          <strong>Disclaimer:</strong> {config?.disclaimer ?? MANDATORY_DISCLAIMER}
        </aside>

        {configError && (
          <div role="alert" className="alert-error">
            {configError}
          </div>
        )}

        {config ? (
          <>
            <LoadCorpusPanel
              config={config}
              isBusy={isAnalyzing}
              onCorpusUpdated={handleCorpusUpdated}
            />

            <FeatureForm
              key={`${config.corpus_source}-${config.corpus_section_count}-${config.jurisdictions.map((j) => j.code).join(",")}`}
              jurisdictions={config.jurisdictions}
              sectors={config.sectors}
              presets={config.presets}
              maxFeatureChars={config.max_feature_chars}
              isAnalyzing={isAnalyzing}
              hasAmendmentPreset={config.amendment_presets.length > 0}
              onSubmit={handleAnalyze}
            />
          </>
        ) : (
          !configError && (
            <section className="card" aria-label="Loading corpus configuration">
              <p className="muted">Loading active regulatory corpus...</p>
            </section>
          )
        )}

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

        {config && (isAnalyzing || report !== null) && (
          <AmendmentPanel
            key={`amd-${config.corpus_source}-${config.corpus_section_count}-${config.jurisdictions.map((j) => j.code).join(",")}`}
            amendmentPresets={config.amendment_presets}
            activeRunId={activeRunId}
            isAnalyzing={isAnalyzing}
            report={report}
            midRunEvents={midRunEvents}
            onReportAmended={(updated) => setReport(updated)}
          />
        )}

        {report && (
          <div className="results-stack" aria-label="Analysis results">
            <div className="summary-two-col">
              <RiskBreakdownPanel risk={report.risk_breakdown} />
              <FeatureProfileCard profile={report.feature_profile} />
            </div>

            <ReportExportBar report={report} />

            <ConflictsList conflicts={report.conflicts} clauseMatrix={report.clause_matrix} />

            <SpecAndArchitecturePanel specVersions={report.spec_versions} />

            <ObligationMatrix
              entries={report.matrix}
              jurisdictions={report.jurisdictions}
              emptyNotices={report.empty_jurisdictions_notices}
            />

            <ResolutionsPanel workarounds={report.workarounds} />

            <CitationAuditPanel
              citationAudit={report.citation_audit}
              rightsGuardAudit={report.rights_guard_audit}
              retrievalLog={report.retrieval_log}
              droppedCount={report.ungrounded_dropped_count}
            />
          </div>
        )}
      </main>

      <footer className="site-footer">
        <p>{config?.disclaimer ?? MANDATORY_DISCLAIMER}</p>
      </footer>
    </div>
  );
}
