"use client";

import React, { useMemo, useState } from "react";
import { AgentTimeline } from "@/components/AgentTimeline";
import { DiffViewer } from "@/components/DiffViewer";
import { FullMatrixView } from "@/components/FullMatrixView";
import { ConflictTypeBadge, SeverityBadge, VerbatimVerifiedBadge } from "@/components/StatusBadge";
import {
  Accordion,
  Badge,
  Button,
  Card,
  Chip,
  Drawer,
  EmptyState,
  ErrorState,
  Tabs,
} from "@/components/ui";
import {
  AlertTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  DownloadIcon,
  ExternalLinkIcon,
  FileTextIcon,
  ScaleIcon,
  ShieldCheckIcon,
} from "@/components/ui/Icons";
import { VerbatimQuote } from "@/components/VerbatimQuote";
import { submitAmendment, triggerFileDownload } from "@/lib/api";
import {
  INITIAL_ITEMS_PER_TAB,
  MAX_QUERY_PREVIEW_CHARS,
  RESULT_TABS,
  type ResultTabId,
} from "@/lib/constants";
import { toFriendlyError, type FriendlyError } from "@/lib/errors";
import type {
  AgentTraceEvent,
  AmendmentInput,
  AmendmentPreset,
  AnalysisReport,
  ConflictItem,
  PolicyRequirement,
  WorkaroundProposal,
} from "@/types/lexforge";

interface ResultsWorkspaceProps {
  report: AnalysisReport;
  amendmentPresets: AmendmentPreset[];
  traceEvents: AgentTraceEvent[];
  midRunEvents: Array<{ event: string; summary: string }>;
  isAnalyzing: boolean;
  onReportAmended: (next: AnalysisReport) => void;
  onEditRerun: () => void;
}

export function ResultsWorkspace({
  report,
  amendmentPresets,
  traceEvents,
  midRunEvents,
  isAnalyzing,
  onReportAmended,
  onEditRerun,
}: ResultsWorkspaceProps) {
  const [activeTab, setActiveTab] = useState<ResultTabId>("conflicts");
  const [expandedTabs, setExpandedTabs] = useState<Partial<Record<ResultTabId, boolean>>>({});
  const [selectedConflict, setSelectedConflict] = useState<ConflictItem | null>(null);
  const [selectedWorkaround, setSelectedWorkaround] = useState<WorkaroundProposal | null>(null);
  const [selectedReq, setSelectedReq] = useState<PolicyRequirement | null>(null);
  const [viewedSectionId, setViewedSectionId] = useState<string | null>(null);
  const [showMatrixDrawer, setShowMatrixDrawer] = useState(false);
  const [showExportDrawer, setShowExportDrawer] = useState(false);
  const [showMarkdownPreview, setShowMarkdownPreview] = useState(false);
  const [showArchDrawer, setShowArchDrawer] = useState(false);
  const [archFormat, setArchFormat] = useState<"mermaid" | "json">("mermaid");
  const [showDiffDrawer, setShowDiffDrawer] = useState(false);

  const latestSpecVer = report.spec_versions[report.spec_versions.length - 1]?.version ?? 1;
  const [specVerOverride, setSpecVerOverride] = useState<{
    latestAtSelect: number;
    ver: number;
  } | null>(null);
  const activeSpecVer =
    specVerOverride && specVerOverride.latestAtSelect === latestSpecVer
      ? specVerOverride.ver
      : latestSpecVer;
  const activeSpecBundle =
    report.spec_versions.find((b) => b.version === activeSpecVer) ??
    report.spec_versions[report.spec_versions.length - 1];

  // Amendment editor state
  const defaultPreset = amendmentPresets[0];
  const [targetSectionId, setTargetSectionId] = useState(defaultPreset?.target_section_id ?? "");
  const [operation, setOperation] = useState<"modify" | "insert" | "repeal">(
    defaultPreset?.operation ?? "modify"
  );
  const [newText, setNewText] = useState(defaultPreset?.new_text ?? "");
  const [amendLabel, setAmendLabel] = useState(defaultPreset?.label ?? "SIMULATED AMENDMENT");
  const [jsonMode, setJsonMode] = useState(false);
  const [rawJson, setRawJson] = useState("");
  const [amending, setAmending] = useState(false);
  const [amendStatus, setAmendStatus] = useState<string | null>(null);
  const [amendError, setAmendError] = useState<FriendlyError | null>(null);

  const uniqueCitations = useMemo(() => {
    const byId = new Map<
      string,
      {
        section_id: string;
        jurisdiction: string;
        instrument: string;
        section_number: string;
        source_url: string;
        snippets: Array<{ text: string; span: string }>;
      }
    >();

    const register = (
      section_id: string,
      jurisdiction: string,
      instrument: string,
      section_number: string,
      source_url: string,
      text: string,
      span: string
    ) => {
      let item = byId.get(section_id);
      if (!item) {
        item = { section_id, jurisdiction, instrument, section_number, source_url, snippets: [] };
        byId.set(section_id, item);
      }
      const trimmed = text.trim();
      if (trimmed && !item.snippets.some((s) => s.text === trimmed)) {
        item.snippets.push({ text: trimmed, span });
      }
    };

    for (const row of report.matrix) {
      register(
        row.section_id,
        row.jurisdiction,
        row.instrument,
        row.section_number,
        row.citation.source_url,
        row.citation.verbatim_quote,
        `chars ${row.citation.char_start}–${row.citation.char_end}`
      );
    }
    for (const cl of report.normalized_clauses) {
      register(
        cl.section_id,
        cl.jurisdiction,
        cl.instrument,
        cl.section_number,
        cl.source_url,
        cl.verbatim_quote,
        `chars ${cl.char_start}–${cl.char_end}`
      );
    }
    for (const conf of report.conflicts) {
      for (const c of conf.citations) {
        register(
          c.section_id,
          c.jurisdiction,
          c.instrument,
          c.section_number,
          c.source_url,
          c.verbatim_quote,
          `chars ${c.char_start}–${c.char_end}`
        );
      }
    }
    return Array.from(byId.values());
  }, [report]);

  const viewedSection = viewedSectionId
    ? (uniqueCitations.find((c) => c.section_id === viewedSectionId) ?? null)
    : null;

  const topWorkaround = report.workarounds[0];
  const recommendation = topWorkaround
    ? `Recommended next step: ${topWorkaround.title}.`
    : "Review proved conflicts and consult qualified legal counsel before launch.";

  const tabItems = RESULT_TABS.map((t) => ({
    ...t,
    count:
      t.id === "conflicts"
        ? report.conflicts.length
        : t.id === "workarounds"
          ? report.workarounds.length
          : t.id === "specs"
            ? (activeSpecBundle?.policy_requirements.length ?? 0)
            : t.id === "citations"
              ? uniqueCitations.length
              : report.latest_diff
                ? 1
                : 0,
  }));

  const isExpanded = (tab: ResultTabId) => Boolean(expandedTabs[tab]);
  const toggleExpanded = (tab: ResultTabId) =>
    setExpandedTabs((prev) => ({ ...prev, [tab]: !prev[tab] }));

  const visibleConflicts = isExpanded("conflicts")
    ? report.conflicts
    : report.conflicts.slice(0, INITIAL_ITEMS_PER_TAB);
  const visibleWorkarounds = isExpanded("workarounds")
    ? report.workarounds
    : report.workarounds.slice(0, INITIAL_ITEMS_PER_TAB);
  const allReqs = activeSpecBundle?.policy_requirements ?? [];
  const visibleReqs = isExpanded("specs") ? allReqs : allReqs.slice(0, INITIAL_ITEMS_PER_TAB);
  const visibleCitations = isExpanded("citations")
    ? uniqueCitations
    : uniqueCitations.slice(0, INITIAL_ITEMS_PER_TAB);

  const handleApplyAmendment = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAmendError(null);
    setAmendStatus(null);
    let payload: AmendmentInput;
    if (jsonMode && rawJson.trim()) {
      try {
        payload = JSON.parse(rawJson) as AmendmentInput;
      } catch (err: unknown) {
        setAmendError(toFriendlyError(err, "amendment"));
        return;
      }
    } else {
      if (!targetSectionId.trim()) {
        setAmendError({
          title: "Target section ID required",
          message: "Pick a preset or paste an active section ID.",
          action: "Check the Citations tab for valid section IDs.",
          technicalDetails: "target_section_id is empty",
        });
        return;
      }
      payload = {
        id: `AMD-${Date.now().toString().slice(-6)}`,
        target_section_id: targetSectionId.trim(),
        operation,
        new_text: newText,
        label: amendLabel.includes("SIMULATED AMENDMENT")
          ? amendLabel
          : `SIMULATED AMENDMENT: ${amendLabel}`,
      };
    }

    setAmending(true);
    try {
      const res = await submitAmendment({ reportId: report.report_id, amendment: payload });
      if (res.report) {
        onReportAmended(res.report);
        setAmendStatus(res.diff?.summary ?? "Applied simulated amendment.");
        setShowDiffDrawer(true);
      }
    } catch (err: unknown) {
      setAmendError(toFriendlyError(err, "amendment"));
    } finally {
      setAmending(false);
    }
  };

  const rejectedCitations = report.citation_audit.filter((a) => a.status === "rejected");

  return (
    <div className="stack nb-rise">
      {/* ONE Verdict Card */}
      <section className="verdict-card" aria-labelledby="verdict-heading">
        <div className="verdict-top">
          <div className="row-wrap">
            <Badge sticker>VERDICT · {report.report_id}</Badge>
            <SeverityBadge severity={report.risk_breakdown.risk_level} />
            <Badge tone="cyan">Risk {report.risk_breakdown.overall_score}/100</Badge>
          </div>
          <Button variant="ghost" size="sm" onClick={onEditRerun}>
            Edit &amp; rerun
          </Button>
        </div>

        <h1 id="verdict-heading" className="verdict-headline">
          {report.conflicts.length} conflict{report.conflicts.length === 1 ? "" : "s"} across{" "}
          {report.jurisdictions.length} jurisdiction{report.jurisdictions.length === 1 ? "" : "s"}
        </h1>

        <p className="verdict-rec clamp-3">{recommendation}</p>

        <div className="row-wrap">
          <Button variant="primary" onClick={() => setShowExportDrawer(true)}>
            <DownloadIcon size={15} />
            <span>Export</span>
          </Button>
          <Button variant="accent" onClick={() => setActiveTab("amendments")}>
            <AlertTriangleIcon size={15} />
            <span>Inject amendment</span>
          </Button>
          {report.latest_diff && (
            <Button variant="cyan" onClick={() => setShowDiffDrawer(true)}>
              View Spec v{report.latest_diff.from_version} &rarr; v{report.latest_diff.to_version}{" "}
              diff
            </Button>
          )}
        </div>
      </section>

      {/* Progressive Disclosure Tabs */}
      <section aria-labelledby="results-tabs-heading">
        <h2 id="results-tabs-heading" className="sr-only">
          Detailed analysis views
        </h2>
        <Tabs
          items={tabItems}
          activeId={activeTab}
          onChange={setActiveTab}
          ariaLabel="Analysis result views"
        />

        {activeTab === "conflicts" && (
          <div
            role="tabpanel"
            id="panel-conflicts"
            aria-labelledby="tab-conflicts"
            className="stack"
          >
            <div className="item-card-head">
              <p className="muted">
                Showing top conflict proofs. Open any card for premises and quotes.
              </p>
              <Button variant="cyan" size="sm" onClick={() => setShowMatrixDrawer(true)}>
                <ScaleIcon size={14} />
                <span>View full matrix</span>
              </Button>
            </div>

            {visibleConflicts.length === 0 ? (
              <EmptyState
                icon={<CheckCircleIcon size={24} />}
                title="No conflicts detected"
                description="No mutually exclusive clause pairs fired for this feature and corpus."
              />
            ) : (
              <div className="stack-sm">
                {visibleConflicts.map((conf) => (
                  <article key={conf.id} className="item-card">
                    <div className="item-card-head">
                      <h3>{conf.title}</h3>
                      <div className="row-wrap">
                        <SeverityBadge severity={conf.severity} />
                        <ConflictTypeBadge type={conf.conflict_type} />
                      </div>
                    </div>
                    <p className="secondary clamp-1">{conf.proof.conclusion}</p>
                    <div className="item-card-foot">
                      <div className="row-wrap">
                        {conf.jurisdictions.map((j) => (
                          <Chip key={`${conf.id}-${j}`}>{j}</Chip>
                        ))}
                      </div>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setSelectedConflict(conf)}
                      >
                        Open proof
                      </Button>
                    </div>
                  </article>
                ))}
              </div>
            )}

            {report.conflicts.length > INITIAL_ITEMS_PER_TAB && (
              <div>
                <Button variant="secondary" size="sm" onClick={() => toggleExpanded("conflicts")}>
                  {isExpanded("conflicts")
                    ? "Show fewer"
                    : `Show more (${report.conflicts.length - INITIAL_ITEMS_PER_TAB} more)`}
                </Button>
              </div>
            )}
          </div>
        )}

        {activeTab === "workarounds" && (
          <div
            role="tabpanel"
            id="panel-workarounds"
            aria-labelledby="tab-workarounds"
            className="stack"
          >
            {visibleWorkarounds.length === 0 ? (
              <EmptyState
                icon={<ShieldCheckIcon size={24} />}
                title="No workarounds emitted"
                description="No corpus-supported mitigation proposals were returned."
              />
            ) : (
              <div className="stack-sm">
                {visibleWorkarounds.map((wk) => (
                  <article key={wk.id} className="item-card">
                    <div className="item-card-head">
                      <h3>
                        #{wk.rank} · {wk.title}
                      </h3>
                      <div className="row-wrap">
                        {wk.status === "irreducible_conflict" ? (
                          <Badge tone="conflict" icon={<AlertTriangleIcon size={12} />}>
                            Irreducible
                          </Badge>
                        ) : (
                          <VerbatimVerifiedBadge />
                        )}
                        <SeverityBadge severity={wk.residual_risk} />
                      </div>
                    </div>
                    <p className="secondary clamp-1">{wk.summary}</p>
                    <div className="item-card-foot">
                      <Chip>{wk.strategy_kind}</Chip>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setSelectedWorkaround(wk)}
                      >
                        View details
                      </Button>
                    </div>
                  </article>
                ))}
              </div>
            )}

            {report.workarounds.length > INITIAL_ITEMS_PER_TAB && (
              <div>
                <Button variant="secondary" size="sm" onClick={() => toggleExpanded("workarounds")}>
                  {isExpanded("workarounds")
                    ? "Show fewer"
                    : `Show more (${report.workarounds.length - INITIAL_ITEMS_PER_TAB} more)`}
                </Button>
              </div>
            )}
          </div>
        )}

        {activeTab === "specs" && (
          <div role="tabpanel" id="panel-specs" aria-labelledby="tab-specs" className="stack">
            <div className="item-card-head">
              <div className="row-wrap" role="group" aria-label="Specification versions">
                {report.spec_versions.map((b) => (
                  <Button
                    key={b.version}
                    variant={b.version === activeSpecVer ? "primary" : "secondary"}
                    size="sm"
                    aria-pressed={b.version === activeSpecVer}
                    onClick={() =>
                      setSpecVerOverride({ latestAtSelect: latestSpecVer, ver: b.version })
                    }
                  >
                    {b.label}
                  </Button>
                ))}
              </div>
              <Button variant="cyan" size="sm" onClick={() => setShowArchDrawer(true)}>
                View architecture blueprint
              </Button>
            </div>

            <div className="stack-sm">
              {visibleReqs.map((req) => (
                <article key={req.req_id} className="item-card">
                  <div className="item-card-head">
                    <h3>
                      <span className="mono">{req.req_id}</span> · {req.title}
                    </h3>
                    <div className="row-wrap">
                      <Badge tone="cyan">v{req.version_created}</Badge>
                      {req.strictest_time_bound_hours !== null && (
                        <Badge tone="conflict">Limit &le; {req.strictest_time_bound_hours}h</Badge>
                      )}
                    </div>
                  </div>
                  <p className="secondary clamp-1">{req.requirement_text}</p>
                  <div className="item-card-foot">
                    <span className="muted mono">
                      {req.linked_conflict_ids.join(", ") || "Mandatory baseline"}
                    </span>
                    <Button variant="secondary" size="sm" onClick={() => setSelectedReq(req)}>
                      Inspect requirement
                    </Button>
                  </div>
                </article>
              ))}
            </div>

            {allReqs.length > INITIAL_ITEMS_PER_TAB && (
              <div>
                <Button variant="secondary" size="sm" onClick={() => toggleExpanded("specs")}>
                  {isExpanded("specs")
                    ? "Show fewer"
                    : `Show more (${allReqs.length - INITIAL_ITEMS_PER_TAB} more)`}
                </Button>
              </div>
            )}
          </div>
        )}

        {activeTab === "citations" && (
          <div
            role="tabpanel"
            id="panel-citations"
            aria-labelledby="tab-citations"
            className="stack"
          >
            <div className="stack-sm">
              {visibleCitations.map((cite) => (
                <article key={cite.section_id} className="item-card">
                  <div className="item-card-head">
                    <h3>{cite.instrument}</h3>
                    <VerbatimVerifiedBadge />
                  </div>
                  <p className="secondary mono clamp-1">{cite.snippets[0]?.text}</p>
                  <div className="item-card-foot">
                    <div className="row-wrap">
                      <Chip>{cite.jurisdiction}</Chip>
                      <Chip>{cite.section_id}</Chip>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => setViewedSectionId(cite.section_id)}
                    >
                      <FileTextIcon size={14} />
                      <span>View full section</span>
                    </Button>
                  </div>
                </article>
              ))}
            </div>

            {uniqueCitations.length > INITIAL_ITEMS_PER_TAB && (
              <div>
                <Button variant="secondary" size="sm" onClick={() => toggleExpanded("citations")}>
                  {isExpanded("citations")
                    ? "Show fewer"
                    : `Show more (${uniqueCitations.length - INITIAL_ITEMS_PER_TAB} more)`}
                </Button>
              </div>
            )}
          </div>
        )}

        {activeTab === "amendments" && (
          <div
            role="tabpanel"
            id="panel-amendments"
            aria-labelledby="tab-amendments"
            className="stack"
          >
            <Card tone="surface">
              <div className="stack">
                <div className="item-card-head">
                  <div>
                    <Badge tone="warning" icon={<AlertTriangleIcon size={13} />}>
                      SIMULATED AMENDMENT
                    </Badge>
                    <h2 style={{ marginTop: "0.4rem" }}>Inject regulatory amendment</h2>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setJsonMode((m) => !m);
                      setRawJson(
                        JSON.stringify(
                          {
                            id: "AMD-CUSTOM",
                            target_section_id: targetSectionId,
                            operation,
                            new_text: newText,
                            label: "SIMULATED AMENDMENT",
                          },
                          null,
                          2
                        )
                      );
                    }}
                  >
                    {jsonMode ? "Form editor" : "Paste JSON"}
                  </Button>
                </div>

                {amendmentPresets.length > 0 && (
                  <div className="row-wrap">
                    {amendmentPresets.map((preset) => (
                      <Chip
                        key={preset.id}
                        selected={
                          targetSectionId === preset.target_section_id &&
                          amendLabel === preset.label
                        }
                        onClick={() => {
                          setTargetSectionId(preset.target_section_id);
                          setOperation(preset.operation);
                          setNewText(preset.new_text);
                          setAmendLabel(preset.label);
                          setAmendError(null);
                        }}
                      >
                        {preset.label}
                      </Chip>
                    ))}
                  </div>
                )}

                <form onSubmit={handleApplyAmendment} className="stack-sm">
                  {jsonMode ? (
                    <div className="form-field">
                      <label htmlFor="amend-json">Amendment JSON</label>
                      <textarea
                        id="amend-json"
                        className="mono"
                        value={rawJson}
                        onChange={(e) => setRawJson(e.target.value)}
                      />
                    </div>
                  ) : (
                    <>
                      <div className="grid-2">
                        <div className="form-field">
                          <label htmlFor="amend-target">Target section ID</label>
                          <input
                            id="amend-target"
                            type="text"
                            className="mono"
                            value={targetSectionId}
                            onChange={(e) => setTargetSectionId(e.target.value)}
                          />
                        </div>
                        <div className="form-field">
                          <label htmlFor="amend-op">Operation</label>
                          <select
                            id="amend-op"
                            value={operation}
                            onChange={(e) =>
                              setOperation(e.target.value as "modify" | "insert" | "repeal")
                            }
                          >
                            <option value="modify">modify</option>
                            <option value="insert">insert</option>
                            <option value="repeal">repeal</option>
                          </select>
                        </div>
                      </div>
                      <div className="form-field">
                        <label htmlFor="amend-text">Simulated amendment text</label>
                        <textarea
                          id="amend-text"
                          className="mono"
                          rows={3}
                          value={newText}
                          onChange={(e) => setNewText(e.target.value)}
                        />
                      </div>
                    </>
                  )}
                  <div className="row-wrap">
                    <Button type="submit" variant="primary" disabled={amending}>
                      {amending ? "Re-evaluating…" : "Apply Simulated Amendment"}
                    </Button>
                    {report.latest_diff && (
                      <Button variant="cyan" onClick={() => setShowDiffDrawer(true)}>
                        Open Spec diff drawer
                      </Button>
                    )}
                  </div>
                </form>

                {amendStatus && (
                  <div
                    role="status"
                    className="nb-badge nb-badge-compatible"
                    style={{ padding: "0.6rem 0.9rem", whiteSpace: "normal" }}
                  >
                    <CheckCircleIcon size={14} />
                    <span>{amendStatus}</span>
                  </div>
                )}

                {amendError && <ErrorState error={amendError} />}
              </div>
            </Card>

            {report.latest_diff && (
              <Card tone="yellow" ariaLabel="Latest specification diff summary">
                <div className="item-card-head">
                  <div>
                    <Badge tone="warning">SIMULATED AMENDMENT</Badge>
                    <h3 style={{ marginTop: "0.35rem" }}>
                      Spec v{report.latest_diff.from_version} &rarr; v
                      {report.latest_diff.to_version}
                    </h3>
                  </div>
                  <Button variant="secondary" size="sm" onClick={() => setShowDiffDrawer(true)}>
                    Open full diff
                  </Button>
                </div>
                <p className="secondary reading-copy" style={{ marginTop: "0.4rem" }}>
                  {report.latest_diff.summary}
                </p>
              </Card>
            )}

            {midRunEvents.length > 0 && (
              <Card tone="paper" flat ariaLabel="Mid-run SSE amendment checkpoints">
                <h3 style={{ marginBottom: "0.5rem" }}>Mid-run SSE checkpoints</h3>
                <ol className="timeline" aria-live="polite">
                  {midRunEvents.map((ev, i) => (
                    <li key={`mre-${i}`} className="timeline-item">
                      <div className="timeline-rail" aria-hidden="true">
                        <span className="timeline-dot timeline-dot-run">
                          <ClockIcon size={12} />
                        </span>
                        <span className="timeline-line" />
                      </div>
                      <div className="stack-sm" style={{ gap: "0.15rem" }}>
                        <strong className="mono">{ev.event}</strong>
                        <p className="muted mono clamp-1">{ev.summary}</p>
                      </div>
                    </li>
                  ))}
                </ol>
              </Card>
            )}
          </div>
        )}
      </section>

      {/* Under the hood Accordion — Collapsed by default */}
      <Accordion
        title="Under the hood"
        subtitle={`${traceEvents.length} trace events · ${report.citation_audit.length} citation checks · ${report.ungrounded_dropped_count} dropped`}
        defaultOpen={false}
      >
        <div className="stack">
          <div className="stack-sm">
            <h3>Agent execution trace</h3>
            <AgentTimeline
              events={traceEvents}
              isAnalyzing={isAnalyzing}
              providerUsed={report.provider_used}
              cacheHit={report.cache_hit}
            />
          </div>

          <div className="stack-sm">
            <h3>Citation audit &amp; Rights Guard</h3>
            <div className="row-wrap">
              <Badge tone="compatible" icon={<CheckCircleIcon size={13} />}>
                {report.citation_audit.length - rejectedCitations.length} verified gates
              </Badge>
              <Badge tone={report.ungrounded_dropped_count > 0 ? "conflict" : "unknown"}>
                {report.ungrounded_dropped_count} ungrounded dropped
              </Badge>
              <Badge tone="cyan">{report.rights_guard_audit.length} Rights Guard checks</Badge>
            </div>
            <div className="stack-sm">
              {report.retrieval_log.slice(0, 5).map((entry, idx) => (
                <div key={`ret-${idx}`} className="item-card" style={{ boxShadow: "none" }}>
                  <div className="row-wrap">
                    <Badge>{entry.jurisdiction ?? "ALL"}</Badge>
                    <code className="muted">{entry.query.slice(0, MAX_QUERY_PREVIEW_CHARS)}</code>
                  </div>
                  <div className="row-wrap">
                    {entry.section_ids_returned.map((sid) => (
                      <Chip key={sid}>{sid}</Chip>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </Accordion>

      {/* Drawers for Progressive Disclosure */}
      <Drawer
        open={selectedConflict !== null}
        onClose={() => setSelectedConflict(null)}
        title={selectedConflict?.title ?? "Conflict proof"}
        subtitle={
          selectedConflict
            ? `${selectedConflict.id} · ${selectedConflict.ontology_rule_id}`
            : undefined
        }
      >
        {selectedConflict && (
          <div className="stack">
            <div className="row-wrap">
              <SeverityBadge severity={selectedConflict.severity} />
              <ConflictTypeBadge type={selectedConflict.conflict_type} />
              <VerbatimVerifiedBadge />
            </div>

            <div className="stack-sm">
              <h4>Given — Numbered premises</h4>
              {selectedConflict.proof.premises.map((p) => (
                <div key={p.premise_number} className="proof-premise">
                  <span className="proof-num">P{p.premise_number}</span>
                  <div>
                    <p className="secondary">{p.text}</p>
                    {p.verbatim_quote && p.section_id && (
                      <VerbatimQuote
                        citation={{
                          section_id: p.section_id,
                          jurisdiction:
                            selectedConflict.citations.find((c) => c.section_id === p.section_id)
                              ?.jurisdiction ??
                            selectedConflict.jurisdictions[0] ??
                            "",
                          instrument:
                            selectedConflict.citations.find((c) => c.section_id === p.section_id)
                              ?.instrument ?? p.section_id,
                          section_number: selectedConflict.citations.find(
                            (c) => c.section_id === p.section_id
                          )?.section_number,
                          verbatim_quote: p.verbatim_quote,
                          source_url: p.source_url,
                        }}
                        maxChars={0}
                        onViewSection={(sid) => setViewedSectionId(sid)}
                      />
                    )}
                  </div>
                </div>
              ))}
            </div>

            <div className="stack-sm">
              <h4>Derivation</h4>
              <ol className="proof-derivation">
                {selectedConflict.proof.derivation_steps.map((s, i) => (
                  <li key={`step-${i}`} className="secondary">
                    {s}
                  </li>
                ))}
              </ol>
            </div>

            <div className="proof-conclusion">
              <h4>&there4; Conclusion</h4>
              <p style={{ marginTop: "0.3rem" }}>{selectedConflict.proof.conclusion}</p>
            </div>
          </div>
        )}
      </Drawer>

      <Drawer
        open={selectedWorkaround !== null}
        onClose={() => setSelectedWorkaround(null)}
        title={selectedWorkaround?.title ?? "Workaround"}
        subtitle={selectedWorkaround?.strategy_kind}
      >
        {selectedWorkaround && (
          <div className="stack">
            <div className="row-wrap">
              <Badge tone="lime">Rank #{selectedWorkaround.rank}</Badge>
              <SeverityBadge severity={selectedWorkaround.residual_risk} />
              <Badge tone="cyan">
                Effort: {selectedWorkaround.engineering_effort.toUpperCase()}
              </Badge>
            </div>
            <p className="secondary reading-copy">{selectedWorkaround.summary}</p>
            {selectedWorkaround.citations.map((c) => (
              <VerbatimQuote
                key={c.section_id}
                citation={c}
                onViewSection={(sid) => setViewedSectionId(sid)}
              />
            ))}
            {selectedWorkaround.implementation_steps.length > 0 && (
              <div>
                <h4>Implementation steps</h4>
                <ul className="secondary">
                  {selectedWorkaround.implementation_steps.map((s, i) => (
                    <li key={`imp-${i}`}>{s}</li>
                  ))}
                </ul>
              </div>
            )}
            <div>
              <h4>Trade-offs</h4>
              <ul className="secondary">
                {selectedWorkaround.trade_offs.map((t, i) => (
                  <li key={`tr-${i}`}>{t}</li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </Drawer>

      <Drawer
        open={selectedReq !== null}
        onClose={() => setSelectedReq(null)}
        title={selectedReq ? `${selectedReq.req_id}: ${selectedReq.title}` : "Requirement"}
        subtitle={selectedReq ? `Version ${selectedReq.version_created}` : undefined}
      >
        {selectedReq && (
          <div className="stack">
            {selectedReq.strictest_time_bound_hours !== null && (
              <Badge tone="conflict">
                Strict limit &le; {selectedReq.strictest_time_bound_hours} hours
              </Badge>
            )}
            <p className="secondary reading-copy">{selectedReq.requirement_text}</p>
            {selectedReq.citations.map((c) => (
              <VerbatimQuote
                key={c.section_id}
                citation={c}
                onViewSection={(sid) => setViewedSectionId(sid)}
              />
            ))}
          </div>
        )}
      </Drawer>

      <Drawer
        open={showArchDrawer}
        onClose={() => setShowArchDrawer(false)}
        title={`Architecture blueprint (v${activeSpecVer})`}
        subtitle="Mermaid source, JSON spec, and plain-language alternative"
        wide
      >
        {activeSpecBundle && (
          <div className="stack">
            <div className="row-wrap">
              <Button
                variant={archFormat === "mermaid" ? "primary" : "secondary"}
                size="sm"
                onClick={() => setArchFormat("mermaid")}
              >
                Mermaid
              </Button>
              <Button
                variant={archFormat === "json" ? "primary" : "secondary"}
                size="sm"
                onClick={() => setArchFormat("json")}
              >
                Spec JSON
              </Button>
            </div>
            <div className="code-viewer" role="region" aria-label="Architecture code" tabIndex={0}>
              <pre>
                {archFormat === "mermaid"
                  ? activeSpecBundle.architecture_spec.mermaid_diagram
                  : JSON.stringify(activeSpecBundle.architecture_spec, null, 2)}
              </pre>
            </div>
            <details className="nb-details">
              <summary>Text description of diagram</summary>
              <pre>
                {`Zones: ${activeSpecBundle.architecture_spec.residency_zones.join(", ")}\n` +
                  `Components: ${activeSpecBundle.architecture_spec.components.map((c) => `${c.name} [${c.zone}]`).join("; ")}\n` +
                  activeSpecBundle.architecture_spec.data_flows
                    .map((f) => `- ${f.source} -> ${f.target} [${f.data_class}]`)
                    .join("\n")}
              </pre>
            </details>
          </div>
        )}
      </Drawer>

      <Drawer
        open={showMatrixDrawer}
        onClose={() => setShowMatrixDrawer(false)}
        title="Full conflict & obligation matrices"
        subtitle={`${report.clause_matrix.length} clause pairs · ${report.matrix.length} obligations`}
        wide
      >
        <FullMatrixView
          report={report}
          onSelectConflict={(cid) => {
            const found = report.conflicts.find((c) => c.id === cid) ?? null;
            if (found) {
              setShowMatrixDrawer(false);
              setSelectedConflict(found);
            }
          }}
          onViewSection={(sid) => setViewedSectionId(sid)}
        />
      </Drawer>

      <Drawer
        open={showExportDrawer}
        onClose={() => setShowExportDrawer(false)}
        title={`Export report (${report.report_id})`}
        subtitle="Structured JSON or safe escaped Markdown"
      >
        <div className="stack">
          <div className="row-wrap">
            <Button
              variant="primary"
              onClick={() =>
                triggerFileDownload(
                  `${report.report_id}.json`,
                  JSON.stringify(report, null, 2),
                  "application/json"
                )
              }
            >
              <DownloadIcon size={14} />
              <span>Export JSON</span>
            </Button>
            <Button
              variant="secondary"
              onClick={() =>
                triggerFileDownload(
                  `${report.report_id}.md`,
                  report.markdown_export,
                  "text/markdown; charset=utf-8"
                )
              }
            >
              <DownloadIcon size={14} />
              <span>Export Markdown</span>
            </Button>
            <Button variant="ghost" onClick={() => setShowMarkdownPreview((p) => !p)}>
              {showMarkdownPreview ? "Hide preview" : "Preview Markdown"}
            </Button>
          </div>
          {showMarkdownPreview && (
            <div className="code-viewer" role="region" aria-label="Markdown preview" tabIndex={0}>
              <pre>{report.markdown_export}</pre>
            </div>
          )}
        </div>
      </Drawer>

      <Drawer
        open={showDiffDrawer && report.latest_diff !== null}
        onClose={() => setShowDiffDrawer(false)}
        title="Simulated amendment diff"
        subtitle={
          report.latest_diff
            ? `Spec v${report.latest_diff.from_version} -> v${report.latest_diff.to_version}`
            : undefined
        }
        wide
      >
        {report.latest_diff && <DiffViewer diff={report.latest_diff} />}
      </Drawer>

      <Drawer
        open={viewedSection !== null}
        onClose={() => setViewedSectionId(null)}
        title={
          viewedSection
            ? `${viewedSection.instrument} — ${viewedSection.section_number}`
            : "Corpus section"
        }
        subtitle={
          viewedSection ? `${viewedSection.jurisdiction} · ${viewedSection.section_id}` : undefined
        }
      >
        {viewedSection && (
          <div className="stack">
            <p className="muted reading-copy">Exact corpus passage(s) retrieved during this run.</p>
            {viewedSection.snippets.map((s, idx) => (
              <figure key={`snip-${idx}`} className="verbatim-box">
                <figcaption className="verbatim-head">
                  <span>EXACT CORPUS TEXT #{idx + 1}</span>
                  <span>{s.span}</span>
                </figcaption>
                <blockquote className="verbatim-quote">&ldquo;{s.text}&rdquo;</blockquote>
              </figure>
            ))}
            {viewedSection.source_url.startsWith("http") && (
              <a
                href={viewedSection.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="source-link"
              >
                <span>Open official public source</span>
                <ExternalLinkIcon size={13} />
              </a>
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}
