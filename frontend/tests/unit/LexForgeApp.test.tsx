import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe } from "jest-axe";
import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AnalyzePageClient } from "@/components/AnalyzePageClient";
import { LandingPage } from "@/components/LandingPage";
import { MANDATORY_DISCLAIMER } from "@/lib/api";
import type { AnalysisReport, ConfigResponse } from "@/types/lexforge";

const SYNTH_CONFIG: ConfigResponse = {
  disclaimer: MANDATORY_DISCLAIMER,
  corpus_source: "Synthetic unit-test fixture corpus",
  corpus_section_count: 4,
  jurisdictions: [
    { code: "ALPHA", name: "Alpha Republic", section_count: 2, instruments: ["Synthetic Act A"] },
    { code: "BETA", name: "Beta Federation", section_count: 2, instruments: ["Synthetic Code B"] },
  ],
  sectors: [
    { value: "fintech", label: "FinTech & Payments" },
    { value: "ai", label: "Artificial Intelligence" },
  ],
  presets: [
    {
      id: "preset-synth",
      title: "Demo: Synthetic Conflict",
      description: "Triggers breach-window clash.",
      feature_description: "Fictional wallet replicating logs from ALPHA to BETA within 72 hours.",
      jurisdictions: ["ALPHA", "BETA"],
      sector: "fintech",
    },
  ],
  amendment_presets: [
    {
      id: "AMD-SYNTH",
      label: "SIMULATED AMENDMENT: Tighten Alpha SLA",
      description: "Tightens window to 6 hours.",
      target_section_id: "SYNTH-ALPHA-SEC-1",
      operation: "modify",
      new_text: "Section 1: Notify within 6 hours.",
    },
  ],
  attributions: [
    {
      instrument: "Synthetic Act A",
      jurisdiction: "ALPHA",
      source_url: "https://example.invalid/alpha",
      attribution: "Synthetic test fixture",
      retrieved_at: "2026-12-04T00:00:00Z",
      source_sha256: "abc",
    },
  ],
  max_feature_chars: 4000,
  provider_mode: "mock",
};

const SYNTH_REPORT: AnalysisReport = {
  report_id: "LF-SYNTH1",
  run_id: "RUN-SYNTH1",
  created_at: "2026-12-04T00:00:00Z",
  disclaimer: MANDATORY_DISCLAIMER,
  corpus_source: "Synthetic unit-test fixture corpus",
  attributions: SYNTH_CONFIG.attributions,
  provider_used: "mock",
  cache_hit: false,
  feature_profile: {
    summary: "Synthetic wallet.",
    data_categories: ["payment_records"],
    data_flows: ["alpha -> beta"],
    purposes: ["payments"],
    user_groups: ["adults"],
    minimum_user_age: null,
    cross_border_transfers: true,
    transfer_destinations: ["BETA"],
    ai_use: false,
    ai_capabilities: [],
    retention_period_days: 1825,
    retention_label: "5 years",
    security_signals: ["breach_notification"],
    feature_facts: ["cross_border_transfer"],
    extraction_confidence: 0.9,
  },
  jurisdictions: ["ALPHA", "BETA"],
  sector: "fintech",
  retrieval_log: [
    {
      query: "fintech breach",
      jurisdiction: "ALPHA",
      section_ids_returned: ["SYNTH-ALPHA-SEC-1"],
    },
  ],
  normalized_clauses: [],
  matrix: [
    {
      jurisdiction: "ALPHA",
      jurisdiction_name: "Alpha Republic",
      section_id: "SYNTH-ALPHA-SEC-1",
      instrument: "Synthetic Act A",
      section_number: "Section 1",
      topic: "breach_notification",
      status: "restricted",
      applicability_rationale: "Applies to notification SLA.",
      citation: {
        section_id: "SYNTH-ALPHA-SEC-1",
        jurisdiction: "ALPHA",
        instrument: "Synthetic Act A",
        section_number: "Section 1",
        char_start: 0,
        char_end: 36,
        verbatim_quote: "Operators shall notify within 72h.",
        source_url: "https://example.invalid/alpha",
      },
    },
  ],
  clause_matrix: [
    {
      clause_a_id: "CL-1",
      clause_b_id: "CL-2",
      section_a_id: "SYNTH-ALPHA-SEC-1",
      section_b_id: "SYNTH-BETA-SEC-2",
      jurisdiction_a: "ALPHA",
      jurisdiction_b: "BETA",
      relation: "conflict",
      conflict_id: "CONF-1",
    },
  ],
  conflicts: [
    {
      id: "CONF-1",
      title: "Breach Window Divergence",
      conflict_type: "stricter_overlap",
      severity: "critical",
      jurisdictions: ["ALPHA", "BETA"],
      clause_a_id: "CL-1",
      clause_b_id: "CL-2",
      ontology_rule_id: "ONT-BREACH",
      citations: [
        {
          section_id: "SYNTH-ALPHA-SEC-1",
          jurisdiction: "ALPHA",
          instrument: "Synthetic Act A",
          section_number: "Section 1",
          char_start: 0,
          char_end: 34,
          verbatim_quote: "Operators shall notify within 72h.",
          source_url: "https://example.invalid/alpha",
        },
      ],
      proof: {
        premises: [
          {
            premise_number: 1,
            kind: "verbatim_clause",
            text: "ALPHA requires 72h.",
            section_id: "SYNTH-ALPHA-SEC-1",
            verbatim_quote: "Operators shall notify within 72h.",
            source_url: "https://example.invalid/alpha",
          },
        ],
        derivation_steps: ["Compare 72h vs 6h."],
        conclusion: "Cannot be satisfied simultaneously because 72h > 6h.",
      },
      confidence: 0.95,
      dependency_section_ids: ["SYNTH-ALPHA-SEC-1"],
    },
    {
      id: "CONF-2",
      title: "Second Conflict",
      conflict_type: "direct_contradiction",
      severity: "high",
      jurisdictions: ["ALPHA"],
      clause_a_id: "CL-3",
      clause_b_id: "CL-4",
      ontology_rule_id: "ONT-LOC",
      citations: [],
      proof: { premises: [], derivation_steps: ["Step 1"], conclusion: "Clash 2." },
      confidence: 0.9,
      dependency_section_ids: [],
    },
    {
      id: "CONF-3",
      title: "Third Conflict",
      conflict_type: "ambiguity_gap",
      severity: "medium",
      jurisdictions: ["BETA"],
      clause_a_id: "CL-5",
      clause_b_id: "CL-6",
      ontology_rule_id: "ONT-AGE",
      citations: [],
      proof: { premises: [], derivation_steps: ["Step 1"], conclusion: "Clash 3." },
      confidence: 0.85,
      dependency_section_ids: [],
    },
    {
      id: "CONF-4",
      title: "Fourth Hidden Conflict",
      conflict_type: "stricter_overlap",
      severity: "low",
      jurisdictions: ["BETA"],
      clause_a_id: "CL-7",
      clause_b_id: "CL-8",
      ontology_rule_id: "ONT-RET",
      citations: [],
      proof: { premises: [], derivation_steps: ["Step 1"], conclusion: "Clash 4." },
      confidence: 0.8,
      dependency_section_ids: [],
    },
  ],
  workarounds: [
    {
      id: "WK-1",
      rank: 1,
      status: "supported",
      strategy_kind: "strictest_common_denominator",
      title: "Adopt 6h SLA globally",
      summary: "Satisfies both deadlines.",
      addresses_conflict_ids: ["CONF-1"],
      citations: [],
      implementation_steps: ["Alert within 6h."],
      trade_offs: ["Higher pager volume."],
      residual_risk: "low",
      engineering_effort: "medium",
      effectiveness_score: 95,
      dependency_section_ids: [],
    },
  ],
  architecture_spec: {
    version: 1,
    residency_zones: ["ALPHA-LOCAL"],
    components: [{ id: "C1", name: "Vault", zone: "ALPHA-LOCAL", purpose: "Store", controls: [] }],
    data_flows: [],
    mermaid_diagram: "flowchart LR\n  API --> Vault",
  },
  policy_requirements: [
    {
      req_id: "REQ-001",
      title: "Enforce 6h SLA",
      requirement_text: "Alert within 6 hours.",
      citations: [],
      linked_conflict_ids: ["CONF-1"],
      linked_workaround_ids: ["WK-1"],
      strictest_time_bound_hours: 6,
      dependency_section_ids: [],
      version_created: 1,
    },
  ],
  spec_versions: [
    {
      version: 1,
      label: "Spec v1",
      created_at: "2026-12-04T00:00:00Z",
      conflicts: [],
      workarounds: [],
      architecture_spec: {
        version: 1,
        residency_zones: ["ALPHA-LOCAL"],
        components: [
          { id: "C1", name: "Vault", zone: "ALPHA-LOCAL", purpose: "Store", controls: [] },
        ],
        data_flows: [],
        mermaid_diagram: "flowchart LR\n  API --> Vault",
      },
      policy_requirements: [
        {
          req_id: "REQ-001",
          title: "Enforce 6h SLA",
          requirement_text: "Alert within 6 hours.",
          citations: [],
          linked_conflict_ids: ["CONF-1"],
          linked_workaround_ids: ["WK-1"],
          strictest_time_bound_hours: 6,
          dependency_section_ids: [],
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
      item_id: "CONF-1",
      section_id: "SYNTH-ALPHA-SEC-1",
      status: "verified",
      reason: "Matched",
      quote_preview: "Operators shall notify within 72h.",
    },
  ],
  rights_guard_audit: [],
  ungrounded_dropped_count: 0,
  empty_jurisdictions_notices: {},
  risk_breakdown: {
    overall_score: 88,
    risk_level: "critical",
    components: [{ factor: "Conflicts", points: 35, max_points: 35, explanation: "High." }],
    formula_summary: "Additive formula.",
  },
  agent_trace: [
    {
      step: 1,
      agent_name: "Orchestrator",
      status: "completed",
      duration_ms: 1.5,
      message: "Done.",
      timestamp: "2026-12-04T00:00:00Z",
    },
  ],
  markdown_export: `# LexForge Report\n\n> ${MANDATORY_DISCLAIMER}`,
};

describe("Neobrutalist Landing and Analyze Wizard", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: query.includes("prefers-reduced-motion"),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    });
  });

  it("renders landing page with real stats, marquee, 4 steps, 4 features, disclaimer, and passes axe", async () => {
    const { container } = render(<LandingPage initialConfig={SYNTH_CONFIG} />);
    expect(
      await screen.findByRole("heading", { name: /Prove regulatory conflicts before you ship/i })
    ).toBeInTheDocument();
    expect(screen.getByText(/Sections in loaded corpus/i)).toBeInTheDocument();
    expect(await screen.findByLabelText("4")).toBeInTheDocument();
    expect(screen.getByText(MANDATORY_DISCLAIMER)).toBeInTheDocument();
    const header = screen.getByRole("banner");
    expect(within(header).queryByText("LF")).not.toBeInTheDocument();
    expect(within(header).getByRole("link", { name: "LexForge home" })).toHaveAttribute(
      "href",
      "/"
    );
    expect(within(header).getByText(/Developed by/i)).toBeInTheDocument();
    const creditLink = within(header).getByRole("link", {
      name: "Giri on GitHub (opens in a new tab)",
    });
    expect(creditLink).toHaveAttribute("href", "https://github.com/girii-73");
    expect(creditLink).toHaveAttribute("target", "_blank");
    expect(creditLink).toHaveAttribute("rel", "noopener noreferrer");

    const footer = screen.getByRole("contentinfo");
    expect(within(footer).getByText("Built for Promptwars SVCT")).toBeInTheDocument();
    expect(within(footer).getByText(/Developed by/i)).toBeInTheDocument();
    const footerGiri = within(footer).getByRole("link", {
      name: "Giri on GitHub (opens in a new tab)",
    });
    expect(footerGiri).toHaveAttribute("href", "https://github.com/girii-73");
    expect(footerGiri).toHaveAttribute("target", "_blank");
    expect(footerGiri).toHaveAttribute("rel", "noopener noreferrer");
    expect(within(footer).getByText(`© ${new Date().getFullYear()} LexForge`)).toBeInTheDocument();
    expect(within(footer).getByText(MANDATORY_DISCLAIMER)).toBeInTheDocument();

    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });

  it("shows cold-start waking banner on /analyze while pinging /api/health", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: "ok" }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(SYNTH_CONFIG), { status: 200 }));

    render(<AnalyzePageClient />);
    expect(screen.getByText(/Waking up the analysis engine/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Online")).toBeInTheDocument();
    });
  });

  it("walks the 3-step wizard, renders verdict card, capped tabs with Show more, drawers, diff, and Under the hood accordion", async () => {
    const user = userEvent.setup();
    const encoder = new TextEncoder();
    const ssePayload =
      `event: run_started\ndata: ${JSON.stringify({ run_id: "RUN-SYNTH1" })}\n\n` +
      `event: trace\ndata: ${JSON.stringify(SYNTH_REPORT.agent_trace[0])}\n\n` +
      `event: report\ndata: ${JSON.stringify(SYNTH_REPORT)}\n\n`;
    const stream = new ReadableStream({
      start(c) {
        c.enqueue(encoder.encode(ssePayload));
        c.close();
      },
    });

    const amendedReport: AnalysisReport = {
      ...SYNTH_REPORT,
      latest_diff: {
        from_version: 1,
        to_version: 2,
        amendment: {
          id: "AMD-SYNTH",
          target_section_id: "SYNTH-ALPHA-SEC-1",
          operation: "modify",
          new_text: "Section 1: Notify within 6 hours.",
          label: "SIMULATED AMENDMENT: Tighten Alpha SLA",
        },
        label: "SIMULATED AMENDMENT: Tighten Alpha SLA",
        impacted_section_ids: ["SYNTH-ALPHA-SEC-1"],
        impacted_item_ids: ["CONF-1"],
        unaffected_item_ids: ["REQ-001"],
        new_conflict_ids: [],
        resolved_conflict_ids: ["CONF-1"],
        changed_conflict_ids: [],
        new_requirement_ids: ["REQ-002"],
        modified_requirement_ids: [],
        unchanged_requirement_ids: ["REQ-001"],
        summary: "Updated SLA to 6h.",
      },
    };

    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(stream, { status: 200, headers: { "Content-Type": "text/event-stream" } })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            status: "applied",
            diff: amendedReport.latest_diff,
            report: amendedReport,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );

    const { container } = render(<AnalyzePageClient initialConfig={SYNTH_CONFIG} />);

    // Step 1 -> Step 2 -> Step 3 -> Run
    await user.click(screen.getByRole("button", { name: /Next: Jurisdictions/i }));
    await user.click(screen.getByRole("button", { name: /Next: Review & run/i }));
    await user.click(screen.getByRole("button", { name: /Analyze Regulatory Conflicts/i }));

    // Verdict Card
    await screen.findByRole("heading", { name: /4 conflicts across 2 jurisdictions/i });

    // Capped at 3 items initially -> Show more reveals 4th
    expect(screen.queryByText("Fourth Hidden Conflict")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Show more \(1 more\)/i }));
    expect(screen.getByText("Fourth Hidden Conflict")).toBeInTheDocument();

    // Open proof drawer & close via Escape
    await user.click(screen.getAllByRole("button", { name: /Open proof/i })[0]!);
    expect(screen.getByRole("dialog", { name: /Breach Window Divergence/i })).toBeInTheDocument();
    await user.keyboard("{Escape}");

    // Open full matrix drawer
    await user.click(screen.getByRole("button", { name: /View full matrix/i }));
    expect(
      screen.getByRole("dialog", { name: /Full conflict & obligation matrices/i })
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Close panel/i }));

    // Under the hood accordion starts collapsed
    const hoodBtn = screen.getByRole("button", { name: /Under the hood/i });
    expect(hoodBtn).toHaveAttribute("aria-expanded", "false");

    // Inject amendment via Amendments tab -> opens diff drawer -> switch to Side-by-side
    await user.click(screen.getByRole("button", { name: /Inject amendment/i }));
    await user.click(screen.getByRole("button", { name: /Apply Simulated Amendment/i }));
    const dialog = await screen.findByRole("dialog", { name: /Simulated amendment diff/i });
    expect(within(dialog).getByText(/RESOLVED CONFLICT:/i)).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: /Side-by-side/i }));
    expect(within(dialog).getByText(/Spec v1 \(Before\)/i)).toBeInTheDocument();
    await user.keyboard("{Escape}");

    const header = screen.getByRole("banner");
    expect(within(header).queryByText("LF")).not.toBeInTheDocument();
    expect(within(header).getByRole("link", { name: "LexForge home" })).toHaveAttribute(
      "href",
      "/"
    );
    expect(within(header).getByText(/Developed by/i)).toBeInTheDocument();
    const creditLink = within(header).getByRole("link", {
      name: "Giri on GitHub (opens in a new tab)",
    });
    expect(creditLink).toHaveAttribute("href", "https://github.com/girii-73");
    expect(creditLink).toHaveAttribute("target", "_blank");
    expect(creditLink).toHaveAttribute("rel", "noopener noreferrer");

    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });
});
