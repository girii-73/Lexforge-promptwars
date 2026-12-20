"use client";

import dynamic from "next/dynamic";
import React, { useCallback, useEffect, useState } from "react";
import { AnalyzeWizard } from "@/components/AnalyzeWizard";
import { LoadCorpusPanel } from "@/components/LoadCorpusPanel";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteNav } from "@/components/SiteNav";
import { Badge, Card, ErrorState, SkeletonGroup } from "@/components/ui";
import { ClockIcon } from "@/components/ui/Icons";
import { useEngineHealth } from "@/hooks/useEngineHealth";
import { fetchConfig, streamAnalysis, submitAmendment } from "@/lib/api";
import {
  DEFAULT_CHECKPOINT_DELAY_SECONDS,
  HEALTH_MAX_WAIT_SECONDS,
  MAX_MID_RUN_SUMMARY_CHARS,
} from "@/lib/constants";
import { toFriendlyError, type FriendlyError } from "@/lib/errors";
import type {
  AgentTraceEvent,
  AnalysisReport,
  AnalysisRequest,
  ConfigResponse,
} from "@/types/lexforge";

const AgentTimeline = dynamic(
  () => import("@/components/AgentTimeline").then((m) => m.AgentTimeline),
  { ssr: true }
);

const ResultsWorkspace = dynamic(
  () => import("@/components/ResultsWorkspace").then((m) => m.ResultsWorkspace),
  { ssr: true }
);

interface AnalyzePageClientProps {
  initialConfig?: ConfigResponse;
}

export function AnalyzePageClient({ initialConfig }: AnalyzePageClientProps) {
  const health = useEngineHealth(Boolean(initialConfig));
  const [config, setConfig] = useState<ConfigResponse | null>(initialConfig ?? null);
  const [configError, setConfigError] = useState<FriendlyError | null>(null);
  const [configLoading, setConfigLoading] = useState(!initialConfig);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState<FriendlyError | null>(null);
  const [lastRequest, setLastRequest] = useState<{
    request: AnalysisRequest;
    withMidRun: boolean;
  } | null>(null);
  const [traceEvents, setTraceEvents] = useState<AgentTraceEvent[]>([]);
  const [midRunEvents, setMidRunEvents] = useState<Array<{ event: string; summary: string }>>([]);
  const [report, setReport] = useState<AnalysisReport | null>(null);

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
      })
      .finally(() => {
        setConfigLoading(false);
      });
    return () => controller.abort();
  }, [initialConfig, health.status]);

  const handleAnalyze = useCallback(
    async (request: AnalysisRequest, withMidRunAmendment: boolean) => {
      setLastRequest({ request, withMidRun: withMidRunAmendment });
      setIsAnalyzing(true);
      setAnalysisError(null);
      setTraceEvents([]);
      setMidRunEvents([]);
      setReport(null);

      const plannedRunId = `RUN-${Date.now().toString(36).toUpperCase()}`;
      let midRunSent = false;

      try {
        const completed = await streamAnalysis(
          request,
          {
            onRunStarted: (rid) => {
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
            onTrace: (event) => setTraceEvents((prev) => [...prev, event]),
            onAmendmentEvent: (eventName, payload) =>
              setMidRunEvents((prev) => [
                ...prev,
                {
                  event: eventName,
                  summary: JSON.stringify(payload).slice(0, MAX_MID_RUN_SUMMARY_CHARS),
                },
              ]),
          },
          {
            runId: plannedRunId,
            checkpointDelay: withMidRunAmendment ? DEFAULT_CHECKPOINT_DELAY_SECONDS : 0,
          }
        );
        setReport(completed);
      } catch (err: unknown) {
        setAnalysisError(toFriendlyError(err, "analysis"));
      } finally {
        setIsAnalyzing(false);
      }
    },
    [config]
  );

  const handleCorpusUpdated = useCallback((nextConfig: ConfigResponse) => {
    setConfig(nextConfig);
    setReport(null);
    setTraceEvents([]);
    setMidRunEvents([]);
    setAnalysisError(null);
  }, []);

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
        {health.status === "waking" && !config && (
          <Card tone="yellow" ariaLabel="Engine cold-start status">
            <div className="stack">
              <div className="row-wrap">
                <ClockIcon size={20} />
                <h1>Waking up the analysis engine (up to 30 seconds)</h1>
                <Badge>
                  Attempt {Math.max(1, health.attempt)} · {health.elapsedSeconds}s
                </Badge>
              </div>
              <p className="secondary reading-copy">
                The backend runs on free-tier hosting that sleeps when idle. Retrying automatically
                with backoff.
              </p>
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
              <SkeletonGroup lines={3} label="Loading analyzer configuration" />
            </div>
          </Card>
        )}

        {health.status === "offline" && health.error && !config && (
          <ErrorState error={health.error} onRetry={health.retry} retryLabel="Retry connection" />
        )}

        {health.status === "online" && !config && configLoading && !configError && (
          <Card>
            <SkeletonGroup lines={4} label="Loading corpus configuration" />
          </Card>
        )}

        {configError && !config && (
          <ErrorState
            error={configError}
            onRetry={health.retry}
            retryLabel="Retry loading corpus"
          />
        )}

        {config && (
          <LoadCorpusPanel
            config={config}
            isBusy={isAnalyzing}
            onCorpusUpdated={handleCorpusUpdated}
          />
        )}

        {config && !report && !isAnalyzing && (
          <AnalyzeWizard
            key={`${config.corpus_source}-${config.corpus_section_count}`}
            jurisdictions={config.jurisdictions}
            sectors={config.sectors}
            presets={config.presets}
            maxFeatureChars={config.max_feature_chars}
            isAnalyzing={isAnalyzing}
            hasAmendmentPreset={config.amendment_presets.length > 0}
            onSubmit={handleAnalyze}
          />
        )}

        {isAnalyzing && (
          <Card tone="surface" ariaLabel="Live analysis progress">
            <div className="stack">
              <h1>Running multi-agent analysis…</h1>
              <AgentTimeline events={traceEvents} isAnalyzing={isAnalyzing} />
            </div>
          </Card>
        )}

        {analysisError && (
          <ErrorState
            error={analysisError}
            onRetry={
              lastRequest
                ? () => void handleAnalyze(lastRequest.request, lastRequest.withMidRun)
                : undefined
            }
            retryLabel="Retry analysis"
          />
        )}

        {config && report && (
          <ResultsWorkspace
            report={report}
            amendmentPresets={config.amendment_presets}
            traceEvents={traceEvents}
            midRunEvents={midRunEvents}
            isAnalyzing={isAnalyzing}
            onReportAmended={(updated) => setReport(updated)}
            onEditRerun={() => {
              setReport(null);
              setAnalysisError(null);
            }}
          />
        )}
      </main>

      <SiteFooter disclaimer={config?.disclaimer} />
    </div>
  );
}
