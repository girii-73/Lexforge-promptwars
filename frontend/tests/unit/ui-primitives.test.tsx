import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe } from "jest-axe";
import React from "react";
import { describe, expect, it, vi } from "vitest";
import { HeroTextReveal } from "@/components/motion/HeroTextReveal";
import { TopicMarquee } from "@/components/motion/TopicMarquee";
import {
  Accordion,
  Badge,
  Button,
  Card,
  Chip,
  Drawer,
  EmptyState,
  ErrorState,
  SkeletonGroup,
  Stepper,
  Table,
  Tabs,
} from "@/components/ui";
import { CheckCircleIcon, InfoIcon } from "@/components/ui/Icons";
import { VerbatimQuote } from "@/components/VerbatimQuote";
import { toFriendlyError } from "@/lib/errors";

describe("Neobrutalist UI primitives and motion helpers", () => {
  it("converts raw Failed to fetch errors into actionable human messages", () => {
    const friendly = toFriendlyError(new TypeError("Failed to fetch"), "health");
    expect(friendly.title).toMatch(/Unable to reach/i);
    expect(friendly.message).toMatch(/waking up/i);
    expect(friendly.action).toMatch(/Retry/i);
    expect(friendly.technicalDetails).toContain("Failed to fetch");
  });

  it("renders accessible primitives, HeroTextReveal, TopicMarquee pause, Tabs, Accordion, Stepper, and VerbatimQuote with zero axe violations", async () => {
    const user = userEvent.setup();
    const onTab = vi.fn();
    const onRetry = vi.fn();
    const onViewSection = vi.fn();

    const { container } = render(
      <main>
        <HeroTextReveal text="Prove regulatory conflicts before you ship." />
        <TopicMarquee topics={["Erasure & Deletion", "Data Localization"]} />
        <Stepper
          steps={[
            { id: 1, label: "Describe" },
            { id: 2, label: "Jurisdictions" },
            { id: 3, label: "Review" },
          ]}
          currentStep={2}
        />
        <Card tone="surface">
          <h2>Sample primitives</h2>
          <Button variant="primary">Run Action</Button>
          <Chip selected>SYNTH</Chip>
          <Badge tone="compatible" icon={<CheckCircleIcon size={12} />}>
            Compatible
          </Badge>
          <Tabs
            items={[
              { id: "conflicts", label: "Conflicts", count: 2 },
              { id: "specs", label: "Specs", count: 1 },
            ]}
            activeId="conflicts"
            onChange={onTab}
            ariaLabel="Sample tabs"
          />
          <div role="tabpanel" id="panel-conflicts" aria-labelledby="tab-conflicts">
            Active tab body
          </div>
          <Accordion title="Under the hood" defaultOpen={false}>
            <p>Hidden trace details.</p>
          </Accordion>
          <SkeletonGroup lines={2} label="Loading sample" />
          <EmptyState
            icon={<InfoIcon size={18} />}
            title="No records"
            description="Run an analysis."
          />
          <ErrorState
            error={toFriendlyError(new Error("HTTP 429 rate limit"), "analysis")}
            onRetry={onRetry}
          />
          <Table ariaLabel="Sample table" caption="Sample data table">
            <thead>
              <tr>
                <th scope="col">ID</th>
                <th scope="col">Quote</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">SEC-1</th>
                <td>
                  <VerbatimQuote
                    citation={{
                      section_id: "SYNTH-SEC-1",
                      jurisdiction: "ALPHA",
                      instrument: "Synthetic Code",
                      section_number: "Section 1",
                      char_start: 0,
                      char_end: 30,
                      verbatim_quote: "Operators shall preserve logs.",
                      source_url: "https://example.invalid/synth-1",
                    }}
                    onViewSection={onViewSection}
                  />
                </td>
              </tr>
            </tbody>
          </Table>
        </Card>
      </main>
    );

    // Hero accessible name is intact once
    expect(
      screen.getByRole("heading", { name: "Prove regulatory conflicts before you ship." })
    ).toBeInTheDocument();

    // Marquee pause toggle (aria-pressed + label flip)
    const pauseBtn = screen.getByRole("button", { name: /^Pause$/i });
    expect(pauseBtn).toHaveAttribute("aria-pressed", "false");
    await user.click(pauseBtn);
    const playBtn = screen.getByRole("button", { name: /^Play$/i });
    expect(playBtn).toHaveAttribute("aria-pressed", "true");
    await user.click(playBtn);
    expect(screen.getByRole("button", { name: /^Pause$/i })).toHaveAttribute(
      "aria-pressed",
      "false"
    );

    // Keyboard tab arrow navigation
    const conflictsTab = screen.getByRole("tab", { name: /Conflicts/i });
    conflictsTab.focus();
    await user.keyboard("{ArrowRight}");
    expect(onTab).toHaveBeenCalledWith("specs");

    // Accordion collapsed by default
    expect(screen.queryByText("Hidden trace details.")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Under the hood/i }));
    expect(screen.getByText("Hidden trace details.")).toBeInTheDocument();

    // Verbatim quote view section hook & Retry button
    await user.click(screen.getByRole("button", { name: /View full section/i }));
    expect(onViewSection).toHaveBeenCalledWith("SYNTH-SEC-1");
    await user.click(screen.getByRole("button", { name: /Retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });

  it("traps focus inside Drawer and closes cleanly on Escape", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    render(
      <Drawer open onClose={onClose} title="Proof Detail" subtitle="ALPHA · SYNTH-1">
        <button type="button">Inner action</button>
      </Drawer>
    );

    expect(screen.getByRole("dialog", { name: /Proof Detail/i })).toBeInTheDocument();
    const closeBtn = screen.getByRole("button", { name: /Close panel/i });
    const innerBtn = screen.getByRole("button", { name: /Inner action/i });
    expect(closeBtn).toHaveFocus();

    await user.tab();
    expect(innerBtn).toHaveFocus();
    await user.tab();
    expect(closeBtn).toHaveFocus();

    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("renders TopicMarquee statically without duplicates under prefers-reduced-motion", () => {
    const originalMatchMedia = window.matchMedia;
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: query.includes("prefers-reduced-motion"),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    });

    try {
      const { container } = render(
        <TopicMarquee topics={["Erasure & Deletion", "Data Localization"]} />
      );
      const section = screen.getByRole("region", { name: "Covered compliance topic categories" });
      expect(section).toHaveAttribute("data-reduced-motion", "true");
      expect(section).toHaveClass("marquee-static");
      expect(container.querySelector(".marquee-group-clone")).not.toBeInTheDocument();
      expect(screen.getAllByText("Erasure & Deletion")).toHaveLength(1);
    } finally {
      Object.defineProperty(window, "matchMedia", {
        writable: true,
        value: originalMatchMedia,
      });
    }
  });
});
