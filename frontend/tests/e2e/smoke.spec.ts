import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.describe("LexForge end-to-end smoke and accessibility", () => {
  test("runs Demo Scenario flow cleanly with zero console errors and zero axe violations", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") {
        consoleErrors.push(msg.text());
      }
    });
    page.on("pageerror", (err) => {
      pageErrors.push(err.message);
    });

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "LexForge" })).toBeVisible();
    await expect(
      page.getByText(/Informational engineering tool — NOT legal advice/i)
    ).toBeVisible();

    const initialAxe = await new AxeBuilder({ page }).analyze();
    expect(initialAxe.violations).toEqual([]);

    // Trigger Demo Scenario preset button and run analysis
    await page.getByRole("button", { name: /Demo: AI Voice Support & Emotion Assistant/i }).click();
    await page.getByRole("button", { name: /Analyze Regulatory Conflicts/i }).click();

    await expect(
      page.getByRole("heading", { name: /Detected Cross-Jurisdictional Conflicts \(5\)/i })
    ).toBeVisible({ timeout: 15_000 });

    await expect(
      page.getByRole("heading", { name: /Jurisdiction .* Obligation Matrix/i })
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: /Ranked Resolution Strategies/i })
    ).toBeVisible();
    await expect(page.getByRole("heading", { name: /Explainable Risk Score/i })).toBeVisible();

    // Expand second conflict item and preview markdown safely
    const conflictButtons = page.locator(".accordion-trigger");
    await expect(conflictButtons).toHaveCount(5);
    await conflictButtons.nth(1).click();
    await expect(conflictButtons.nth(1)).toHaveAttribute("aria-expanded", "true");

    await page.getByRole("button", { name: /Preview Markdown/i }).click();
    await expect(page.locator("#markdown-preview-region")).toBeVisible();

    // Verify zero axe violations on populated Light mode results
    const lightResultsAxe = await new AxeBuilder({ page }).analyze();
    expect(lightResultsAxe.violations).toEqual([]);

    // Toggle Dark mode and verify zero axe violations on Dark mode results
    await page.getByRole("button", { name: /dark mode/i }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

    const darkResultsAxe = await new AxeBuilder({ page }).analyze();
    expect(darkResultsAxe.violations).toEqual([]);

    expect(consoleErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
  });
});
