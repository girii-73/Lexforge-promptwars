import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe } from "jest-axe";
import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { LexForgeApp } from "@/components/LexForgeApp";
import type { AnalysisReport, ConfigResponse } from "@/types/lexforge";

const MOCK_CONFIG: ConfigResponse = {
  jurisdictions: [
    {
      code: "EU",
      name: "European Union",
      region: "Europe",
      regulator: "EDPB",
      data_file: "eu.json",
      default_enabled: true,
    },
    {
      code: "IN",
      name: "India",
      region: "South Asia",
      regulator: "CERT-In / DPB",
      data_file: "in.json",
      default_enabled: true,
    },
  ],
  sectors: [
    { value: "ai", label: "Artificial Intelligence & Automation" },
    { value: "fintech", label: "FinTech & Payments" },
  ],
  presets: [
    {
      id: "preset-demo",
      title: "Demo: AI Voice Support",
      description: "Demo preset",
      feature_description:
        "AI-powered customer support assistant recording voice calls and emotion for users aged 13+.",
      jurisdictions: ["EU", "IN"],
      sector: "ai",
    },
  ],
  max_feature_chars: 4000,
  provider_mode: "mock",
};

const MOCK_REPORT: AnalysisReport = {
  report_id: "LF-TEST1234",
  created_at: "2026-12-04T00:00:00Z",
  disclaimer: "Informational engineering analysis only — NOT legal advice.",
  provider_used: "mock",
  cache_hit: false,
  feature_profile: {
    summary: "AI customer support voice bot",
    data_categories: ["voice_audio_biometrics", "emotion_affect_inference"],
    data_flows: ["user -> api", "api -> us_vendor"],
    purposes: ["customer_support"],
    user_groups: ["general_consumers", "minors_aged_13_plus"],
    minimum_user_age: 13,
    cross_border_transfers: true,
    transfer_destinations: ["US"],
    ai_use: true,
    ai_capabilities: ["emotion_recognition"],
    retention_period_days: 1825,
    retention_label: "5 years (1825 days)",
    security_signals: ["incident_notification_surface"],
    extraction_confidence: 0.88,
  },
  jurisdictions: ["EU", "IN"],
  sector: "ai",
  matrix: [
    {
      jurisdiction: "IN",
      jurisdiction_name: "India",
      provision_id: "IN-DPDP-SEC9",
      instrument: "DPDP Act 2023",
      article_section: "Section 9",
      topic: "Children",
      obligation_summary: "Parental consent required under 18; no behavioral monitoring.",
      status: "prohibited_or_high_risk",
      applicability_rationale: "Feature permits 13+ users with emotion monitoring.",
      source_url: "https://www.meity.gov.in/",
      verified: false,
      needs_human_legal_review: true,
    },
  ],
  conflicts: [
    {
      id: "CONF-AGE-OF-CONSENT",
      title: "Age-of-Consent & Minor Tracking Clash",
      conflict_type: "direct_contradiction",
      severity: "critical",
      jurisdictions: ["EU", "IN"],
      citations: [
        {
          provision_id: "EU-GDPR-ART8",
          jurisdiction: "EU",
          instrument: "GDPR",
          article_section: "Article 8",
          source_url: "https://eur-lex.europa.eu/eli/reg/2016/679/oj",
          verified: true,
        },
        {
          provision_id: "IN-DPDP-SEC9",
          jurisdiction: "IN",
          instrument: "DPDP Act 2023",
          article_section: "Section 9",
          source_url: "https://www.meity.gov.in/",
          verified: false,
        },
      ],
      summary: "Uniform 13+ onboarding violates under-18 parental consent and monitoring ban.",
      mechanism: "GDPR Art. 8 sets 16 default while DPDP s.9 sets 18.",
      rule_id: "RULE-AGE-OF-CONSENT",
      confidence: 0.75,
      verified: false,
      needs_human_legal_review: true,
      review_reason: "Pending live DPDP verification.",
    },
  ],
  resolutions: [
    {
      id: "RES-FEATURE-FLAGS",
      rank: 1,
      strategy_type: "feature_flags",
      title: "Capability Feature Flags",
      summary: "Gate emotion inference by jurisdiction and age.",
      addresses_conflict_ids: ["CONF-AGE-OF-CONSENT"],
      implementation_steps: ["Disable emotion scoring for under-18 users."],
      trade_offs: ["Reduces feature parity."],
      residual_risk: "low",
      engineering_effort: "medium",
      effectiveness_score: 90,
    },
  ],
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
  unverified_count: 1,
  human_review_required: true,
  markdown_export: "# LexForge Report\n\n> NOT legal advice",
};

describe("LexForgeApp", () => {
  beforeEach(() => {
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

  it("renders accessible landmarks, skip link, validation, and theme toggle with zero axe violations", async () => {
    const user = userEvent.setup();
    const { container } = render(<LexForgeApp initialConfig={MOCK_CONFIG} />);

    expect(screen.getByRole("link", { name: /skip to main content/i })).toBeInTheDocument();
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("contentinfo")).toBeInTheDocument();
    expect(
      screen.getByText(/Informational engineering tool — NOT legal advice/i)
    ).toBeInTheDocument();

    const results = await axe(container);
    expect(results).toHaveNoViolations();

    // Validation check on cleared description
    await user.click(screen.getByRole("button", { name: /clear description/i }));
    await user.click(screen.getByRole("button", { name: /analyze regulatory conflicts/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/at least 10 characters/i);

    // Theme toggle check
    const themeBtn = screen.getByRole("button", { name: /dark mode/i });
    await user.click(themeBtn);
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("streams SSE results, expands conflict details, previews markdown, and passes axe", async () => {
    const user = userEvent.setup();
    const encoder = new TextEncoder();
    const ssePayload =
      `event: trace\ndata: ${JSON.stringify(MOCK_REPORT.agent_trace[0])}\n\n` +
      `event: report\ndata: ${JSON.stringify(MOCK_REPORT)}\n\n`;

    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(encoder.encode(ssePayload));
        controller.close();
      },
    });

    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(stream, {
        status: 200,
        headers: { "Content-Type": "text/event-stream" },
      })
    );

    const { container } = render(<LexForgeApp initialConfig={MOCK_CONFIG} />);
    await user.click(screen.getByRole("button", { name: /analyze regulatory conflicts/i }));

    await waitFor(() => {
      expect(screen.getByText(/Detected Cross-Jurisdictional Conflicts/i)).toBeInTheDocument();
    });

    // Check matrix table semantics
    const table = screen.getByRole("table");
    expect(within(table).getByText("DPDP Act 2023")).toBeInTheDocument();

    // Check dynamically-loaded Risk score & export markdown preview
    await screen.findByRole("heading", { name: /Explainable Risk Score/i });
    expect(
      screen.getByText(
        (_, node) => node?.className === "risk-score-value" && node.textContent === "72/100"
      )
    ).toBeInTheDocument();
    const previewBtn = await screen.findByRole("button", { name: /preview markdown/i });
    await user.click(previewBtn);
    expect(screen.getByText(/# LexForge Report/i)).toBeInTheDocument();

    // Filter matrix & conflicts controls work cleanly
    const matrixSelect = screen.getByLabelText(/filter matrix by jurisdiction/i);
    await user.selectOptions(matrixSelect, "IN");
    expect(within(table).getByText("DPDP Act 2023")).toBeInTheDocument();

    const conflictFilter = screen.getByLabelText(/filter conflicts by type/i);
    await user.selectOptions(conflictFilter, "ambiguity_gap");
    expect(screen.getByText(/no conflicts match/i)).toBeInTheDocument();
    await user.selectOptions(conflictFilter, "ALL");

    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });
});
