import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe } from "jest-axe";
import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { LexForgeApp } from "@/components/LexForgeApp";
import { MANDATORY_DISCLAIMER } from "@/lib/api";
import type { AnalysisReport, ConfigResponse } from "@/types/lexforge";

const SYNTHETIC_CONFIG: ConfigResponse = {
  disclaimer: MANDATORY_DISCLAIMER,
  corpus_source: "Synthetic unit-test fixture corpus",
  corpus_section_count: 2,
  jurisdictions: [
    {
      code: "ALPHA",
      name: "Alpha Republic",
      section_count: 1,
      instruments: ["Synthetic Telemetry Act"],
    },
    {
      code: "BETA",
      name: "Beta Federation",
      section_count: 1,
      instruments: ["Synthetic Audit Code"],
    },
  ],
  sectors: [
    { value: "fintech", label: "FinTech & Payments" },
    { value: "ai", label: "Artificial Intelligence & Automation" },
  ],
  presets: [
    {
      id: "preset-synth",
      title: "Demo: Synthetic Cross-Border Conflict",
      description: "Synthetic fixture testing breach reporting & residency clashes.",
      feature_description:
        "Fictional wallet replicating payment logs from ALPHA to BETA while reporting incidents in 72 hours.",
      jurisdictions: ["ALPHA", "BETA"],
      sector: "fintech",
    },
  ],
  amendment_presets: [
    {
      id: "AMD-SYNTH",
      label: "SIMULATED AMENDMENT: Tighten Alpha Notification SLA",
      description: "Changes ALPHA incident window from 72 hours to 6 hours.",
      target_section_id: "SYNTH-ALPHA-SEC-1",
      operation: "modify",
      new_text:
        "Section 1: Operators shall report security incidents within 6 hours without undue delay.",
    },
  ],
  attributions: [
    {
      instrument: "Synthetic Telemetry Act",
      jurisdiction: "ALPHA",
      source_url: "https://example.invalid/alpha-act",
      attribution: "Synthetic test fixture (synthetic: true)",
      retrieved_at: "2026-12-04T00:00:00Z",
      source_sha256: "abc123",
    },
  ],
  max_feature_chars: 4000,
  provider_mode: "mock",
};

const SYNTH_TEXT_A =
  "Section 1: Operators shall notify incidents within 72 hours and erase records upon request.";
const SYNTH_TEXT_B =
  "Section 2: Payment records shall be stored exclusively locally for supervisory audit within 6 hours.";

const SYNTHETIC_REPORT: AnalysisReport = {
  report_id: "LF-SYNTH1",
  run_id: "RUN-SYNTH1",
  created_at: "2026-12-04T00:00:00Z",
  disclaimer: MANDATORY_DISCLAIMER,
  corpus_source: "Synthetic unit-test fixture corpus",
  attributions: SYNTHETIC_CONFIG.attributions,
  provider_used: "mock",
  cache_hit: false,
  feature_profile: {
    summary: "Synthetic wallet replicating logs across borders.",
    data_categories: ["payment_records", "audit_logs"],
    data_flows: ["alpha -> beta"],
    purposes: ["payments"],
    user_groups: ["adult_consumers"],
    minimum_user_age: null,
    cross_border_transfers: true,
    transfer_destinations: ["BETA"],
    ai_use: false,
    ai_capabilities: [],
    retention_period_days: 1825,
    retention_label: "5 years",
    security_signals: ["breach_notification"],
    feature_facts: ["cross_border_transfer", "breach_notification_window"],
    extraction_confidence: 0.9,
  },
  jurisdictions: ["ALPHA", "BETA"],
  sector: "fintech",
  retrieval_log: [
    {
      query: "fintech localization breach audit",
      jurisdiction: "ALPHA",
      section_ids_returned: ["SYNTH-ALPHA-SEC-1"],
    },
    {
      query: "fintech localization breach audit",
      jurisdiction: "BETA",
      section_ids_returned: ["SYNTH-BETA-SEC-2"],
    },
  ],
  normalized_clauses: [],
  matrix: [
    {
      jurisdiction: "ALPHA",
      jurisdiction_name: "Alpha Republic",
      section_id: "SYNTH-ALPHA-SEC-1",
      instrument: "Synthetic Telemetry Act",
      section_number: "Section 1",
      topic: "breach_notification",
      status: "restricted",
      applicability_rationale: "Applies to incident notification window.",
      citation: {
        section_id: "SYNTH-ALPHA-SEC-1",
        jurisdiction: "ALPHA",
        instrument: "Synthetic Telemetry Act",
        section_number: "Section 1",
        char_start: 0,
        char_end: SYNTH_TEXT_A.length,
        verbatim_quote: SYNTH_TEXT_A,
        source_url: "https://example.invalid/alpha-act",
      },
    },
    {
      jurisdiction: "BETA",
      jurisdiction_name: "Beta Federation",
      section_id: "SYNTH-BETA-SEC-2",
      instrument: "Synthetic Audit Code",
      section_number: "Section 2",
      topic: "localization",
      status: "prohibited_or_high_risk",
      applicability_rationale: "Applies to payment data residency.",
      citation: {
        section_id: "SYNTH-BETA-SEC-2",
        jurisdiction: "BETA",
        instrument: "Synthetic Audit Code",
        section_number: "Section 2",
        char_start: 0,
        char_end: SYNTH_TEXT_B.length,
        verbatim_quote: SYNTH_TEXT_B,
        source_url: "https://example.invalid/beta-code",
      },
    },
  ],
  clause_matrix: [
    {
      clause_a_id: "CL-A1",
      clause_b_id: "CL-B1",
      section_a_id: "SYNTH-ALPHA-SEC-1",
      section_b_id: "SYNTH-BETA-SEC-2",
      jurisdiction_a: "ALPHA",
      jurisdiction_b: "BETA",
      relation: "conflict",
      conflict_id: "CONF-SYNTH-001",
    },
  ],
  conflicts: [
    {
      id: "CONF-SYNTH-001",
      title: "Incident Reporting Window Divergence",
      conflict_type: "stricter_overlap",
      severity: "critical",
      jurisdictions: ["ALPHA", "BETA"],
      clause_a_id: "CL-A1",
      clause_b_id: "CL-B1",
      ontology_rule_id: "ONT-BREACH-WINDOW",
      citations: [
        {
          section_id: "SYNTH-ALPHA-SEC-1",
          jurisdiction: "ALPHA",
          instrument: "Synthetic Telemetry Act",
          section_number: "Section 1",
          char_start: 0,
          char_end: SYNTH_TEXT_A.length,
          verbatim_quote: SYNTH_TEXT_A,
          source_url: "https://example.invalid/alpha-act",
        },
        {
          section_id: "SYNTH-BETA-SEC-2",
          jurisdiction: "BETA",
          instrument: "Synthetic Audit Code",
          section_number: "Section 2",
          char_start: 0,
          char_end: SYNTH_TEXT_B.length,
          verbatim_quote: SYNTH_TEXT_B,
          source_url: "https://example.invalid/beta-code",
        },
      ],
      proof: {
        premises: [
          {
            premise_number: 1,
            kind: "verbatim_clause",
            text: "ALPHA [SYNTH-ALPHA-SEC-1]",
            section_id: "SYNTH-ALPHA-SEC-1",
            verbatim_quote: SYNTH_TEXT_A,
            source_url: "https://example.invalid/alpha-act",
          },
          {
            premise_number: 2,
            kind: "feature_fact",
            text: "Feature fact: cross_border_transfer",
          },
        ],
        derivation_steps: ["Compare 72h limit against 6h strictest mandate."],
        conclusion: "Cannot be satisfied simultaneously because 72h exceeds 6h mandatory limit.",
      },
      confidence: 0.96,
      dependency_section_ids: ["SYNTH-ALPHA-SEC-1", "SYNTH-BETA-SEC-2"],
    },
  ],
  workarounds: [
    {
      id: "WK-SYNTH-1",
      rank: 1,
      status: "supported",
      strategy_kind: "strictest_common_denominator",
      title: "Enforce 6h Reporting Pipeline",
      summary: "Satisfy both windows by adopting the strictest 6-hour statutory deadline.",
      addresses_conflict_ids: ["CONF-SYNTH-001"],
      citations: [
        {
          section_id: "SYNTH-BETA-SEC-2",
          jurisdiction: "BETA",
          instrument: "Synthetic Audit Code",
          section_number: "Section 2",
          char_start: 0,
          char_end: SYNTH_TEXT_B.length,
          verbatim_quote: SYNTH_TEXT_B,
          source_url: "https://example.invalid/beta-code",
        },
      ],
      implementation_steps: ["Wire incident pager to 6h SLA."],
      trade_offs: ["Higher on-call alert volume."],
      residual_risk: "low",
      engineering_effort: "medium",
      effectiveness_score: 94,
      dependency_section_ids: ["SYNTH-BETA-SEC-2"],
    },
  ],
  architecture_spec: {
    version: 1,
    residency_zones: ["BETA-LOCAL", "ALPHA-EDGE"],
    components: [
      {
        id: "COMP-BETA-VAULT",
        name: "Beta Local Vault",
        zone: "BETA-LOCAL",
        purpose: "Store Beta records locally.",
        controls: ["local-enclave"],
      },
    ],
    data_flows: [
      {
        source: "Edge API",
        target: "Beta Local Vault",
        data_class: "payment_records",
        safeguard: "TLS + regional pinning",
      },
    ],
    mermaid_diagram: "flowchart LR\n  Edge --> BetaVault",
  },
  policy_requirements: [
    {
      req_id: "REQ-001",
      title: "Enforce 6h Breach SLA",
      requirement_text: "Mandatory telemetry alert dispatched within 6 hours.",
      citations: [
        {
          section_id: "SYNTH-BETA-SEC-2",
          jurisdiction: "BETA",
          instrument: "Synthetic Audit Code",
          section_number: "Section 2",
          char_start: 0,
          char_end: SYNTH_TEXT_B.length,
          verbatim_quote: SYNTH_TEXT_B,
          source_url: "https://example.invalid/beta-code",
        },
      ],
      linked_conflict_ids: ["CONF-SYNTH-001"],
      linked_workaround_ids: ["WK-SYNTH-1"],
      strictest_time_bound_hours: 6,
      dependency_section_ids: ["SYNTH-BETA-SEC-2"],
      version_created: 1,
    },
  ],
  spec_versions: [
    {
      version: 1,
      label: "Initial Spec (v1)",
      created_at: "2026-12-04T00:00:00Z",
      conflicts: [],
      workarounds: [],
      architecture_spec: {
        version: 1,
        residency_zones: ["BETA-LOCAL", "ALPHA-EDGE"],
        components: [
          {
            id: "COMP-BETA-VAULT",
            name: "Beta Local Vault",
            zone: "BETA-LOCAL",
            purpose: "Store Beta records locally.",
            controls: ["local-enclave"],
          },
        ],
        data_flows: [],
        mermaid_diagram: "flowchart LR\n  Edge --> BetaVault",
      },
      policy_requirements: [
        {
          req_id: "REQ-001",
          title: "Enforce 6h Breach SLA",
          requirement_text: "Mandatory telemetry alert dispatched within 6 hours.",
          citations: [],
          linked_conflict_ids: ["CONF-SYNTH-001"],
          linked_workaround_ids: ["WK-SYNTH-1"],
          strictest_time_bound_hours: 6,
          dependency_section_ids: ["SYNTH-BETA-SEC-2"],
          version_created: 1,
        },
      ],
      diff_from_previous: null,
    },
  ],
  latest_diff: null,
  citation_audit: [
    {
      item_type: "conflict",
      item_id: "CONF-SYNTH-001",
      section_id: "SYNTH-ALPHA-SEC-1",
      status: "verified",
      reason: "Exact normalized substring match.",
      quote_preview: SYNTH_TEXT_A,
    },
  ],
  rights_guard_audit: [
    {
      right_id: "RG-001",
      topic: "breach_notification",
      mandatory_section_id: "SYNTH-BETA-SEC-2",
      mandatory_quote: SYNTH_TEXT_B,
      parsed_limit_hours: 6,
      target_item_id: "WK-SYNTH-1",
      target_type: "workaround",
      decision: "passed",
      reason: "Preserves 6h statutory deadline.",
    },
  ],
  ungrounded_dropped_count: 0,
  empty_jurisdictions_notices: {},
  risk_breakdown: {
    overall_score: 72,
    risk_level: "high",
    components: [
      {
        factor: "Conflict Severity & Breadth",
        points: 20,
        max_points: 35,
        explanation: "1 critical conflict detected.",
      },
    ],
    formula_summary: "Additive weighted risk formula.",
  },
  agent_trace: [
    {
      step: 1,
      agent_name: "Orchestrator",
      status: "completed",
      duration_ms: 1.0,
      message: "Completed orchestration.",
      timestamp: "2026-12-04T00:00:00Z",
    },
  ],
  markdown_export: `# LexForge Report\n\n> ${MANDATORY_DISCLAIMER}`,
};

describe("LexForgeApp", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: vi.fn().mockImplementation(() => ({
        matches: false,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    });
  });

  it("renders landmarks, verbatim disclaimer, validation, corpus upload panel, and theme toggle cleanly", async () => {
    const user = userEvent.setup();
    const { container } = render(<LexForgeApp initialConfig={SYNTHETIC_CONFIG} />);

    expect(screen.getByRole("link", { name: /skip to main content/i })).toBeInTheDocument();
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("contentinfo")).toBeInTheDocument();
    expect(
      screen.getAllByText(new RegExp(MANDATORY_DISCLAIMER, "i")).length
    ).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole("heading", { name: /Load Corpus & Provenance/i })).toBeInTheDocument();

    const results = await axe(container);
    expect(results).toHaveNoViolations();

    // Validation check on cleared description
    await user.click(screen.getByRole("button", { name: /clear description/i }));
    await user.click(screen.getByRole("button", { name: /analyze regulatory conflicts/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/at least 10 characters/i);

    // Live corpus upload flow (mocked API response)
    const uploadedConfig: ConfigResponse = {
      ...SYNTHETIC_CONFIG,
      corpus_source: "Uploaded corpus",
      corpus_section_count: 1,
      jurisdictions: [
        {
          code: "GAMMA",
          name: "Gamma Commonwealth",
          section_count: 1,
          instruments: ["Gamma Uploaded Act"],
        },
      ],
    };
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify(uploadedConfig), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    const fileInput = screen.getByLabelText(/upload custom corpus/i) as HTMLInputElement;
    const mdFile = new File(["# Section 1\nGamma privacy mandate."], "gamma.md", {
      type: "text/markdown",
    });
    await user.upload(fileInput, mdFile);
    await user.click(screen.getByRole("button", { name: /load uploaded corpus/i }));

    await waitFor(() => {
      expect(screen.getByText(/Loaded 1 section\(s\) from uploaded corpus/i)).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    // Theme toggle check
    const themeBtn = screen.getByRole("button", { name: /dark mode/i });
    await user.click(themeBtn);
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("streams SSE results, shows formal proofs, specs, audits, post-run amendment diff, and passes axe", async () => {
    const user = userEvent.setup();
    const encoder = new TextEncoder();
    const ssePayload =
      `event: run_started\ndata: ${JSON.stringify({ run_id: "RUN-SYNTH1" })}\n\n` +
      `event: trace\ndata: ${JSON.stringify(SYNTHETIC_REPORT.agent_trace[0])}\n\n` +
      `event: report\ndata: ${JSON.stringify(SYNTHETIC_REPORT)}\n\n`;

    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(encoder.encode(ssePayload));
        controller.close();
      },
    });

    const amendedReport: AnalysisReport = {
      ...SYNTHETIC_REPORT,
      latest_diff: {
        from_version: 1,
        to_version: 2,
        amendment: {
          id: "AMD-SYNTH",
          target_section_id: "SYNTH-ALPHA-SEC-1",
          operation: "modify",
          new_text: "Section 1: Operators shall report security incidents within 6 hours.",
          label: "SIMULATED AMENDMENT: Tighten Alpha Notification SLA",
        },
        label: "SIMULATED AMENDMENT: Tighten Alpha Notification SLA",
        impacted_section_ids: ["SYNTH-ALPHA-SEC-1"],
        impacted_item_ids: ["CONF-SYNTH-001", "REQ-001"],
        unaffected_item_ids: ["COMP-BETA-VAULT"],
        new_conflict_ids: [],
        resolved_conflict_ids: [],
        changed_conflict_ids: ["CONF-SYNTH-001"],
        new_requirement_ids: ["REQ-002"],
        modified_requirement_ids: ["REQ-001"],
        unchanged_requirement_ids: [],
        summary: "Updated ALPHA SLA from 72h to 6h.",
      },
      spec_versions: [
        ...SYNTHETIC_REPORT.spec_versions,
        {
          version: 2,
          label: "Amended Spec (v2)",
          created_at: "2026-12-04T00:01:00Z",
          conflicts: SYNTHETIC_REPORT.conflicts,
          workarounds: SYNTHETIC_REPORT.workarounds,
          architecture_spec: {
            ...SYNTHETIC_REPORT.architecture_spec,
            version: 2,
          },
          policy_requirements: [
            ...SYNTHETIC_REPORT.policy_requirements,
            {
              req_id: "REQ-002",
              title: "Alpha 6h Alignment",
              requirement_text: "Enforce 6h SLA in Alpha edge ingest.",
              citations: [],
              linked_conflict_ids: [],
              linked_workaround_ids: ["WK-SYNTH-1"],
              strictest_time_bound_hours: 6,
              dependency_section_ids: ["SYNTH-ALPHA-SEC-1"],
              version_created: 2,
            },
          ],
          diff_from_previous: null,
        },
      ],
    };

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(stream, {
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
        })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            status: "applied",
            run_id: "RUN-SYNTH1",
            diff: amendedReport.latest_diff,
            report: amendedReport,
          }),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }
        )
      );

    const { container } = render(<LexForgeApp initialConfig={SYNTHETIC_CONFIG} />);
    await user.click(screen.getByRole("button", { name: /analyze regulatory conflicts/i }));

    await waitFor(() => {
      expect(screen.getByText(/Formal Conflict Proofs & Clause Matrix \(1\)/i)).toBeInTheDocument();
    });

    // Risk score (dynamically imported) & specification assertions
    await screen.findByRole("heading", { name: /Explainable Risk Score/i });
    expect(
      screen.getByText(
        (_, node) => node?.className === "risk-score-value" && node.textContent === "72/100"
      )
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /Compliant Architecture & Policy Specification \(v1\)/i })
    ).toBeInTheDocument();

    // Toggle Clause x Clause matrix and inspect/toggle formal proof accordion
    await user.click(screen.getByRole("button", { name: /view clause x clause matrix/i }));
    expect(
      screen.getByRole("region", { name: /clause by clause compatibility matrix/i })
    ).toBeInTheDocument();

    const trigger = screen.getByRole("button", { name: /CONF-SYNTH-001/i });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(
      screen.getByText(/Cannot be satisfied simultaneously because 72h exceeds 6h/i)
    ).toBeInTheDocument();
    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "true");

    // Check Matrix table contains synthetic instrument
    const matrixTable = screen.getByRole("table", {
      name: /Corpus-grounded obligation matrix/i,
    });
    expect(within(matrixTable).getByText("Synthetic Telemetry Act")).toBeInTheDocument();

    // Check Audit logs expansion
    await user.click(screen.getByRole("button", { name: /inspect audit logs/i }));
    expect(screen.getByText(/Per-Run Retrieval Log/i)).toBeInTheDocument();
    expect(screen.getByText(/Rights Guard Decisions/i)).toBeInTheDocument();

    // Toggle markdown preview
    await user.click(screen.getByRole("button", { name: /preview markdown/i }));
    expect(screen.getByText(/# LexForge Report/i)).toBeInTheDocument();

    // Apply simulated amendment post-run and check v1 -> v2 diff and Spec v2 auto-selection
    await user.click(screen.getByRole("button", { name: /apply simulated amendment to spec/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /SIMULATED AMENDMENT.*Spec v1 → v2/i })
      ).toBeInTheDocument();
    });
    expect(
      screen.getByRole("heading", { name: /Compliant Architecture & Policy Specification \(v2\)/i })
    ).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);

    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });
});
