import { expect, test } from "@playwright/test";
import demo from "../figures/demo.json";

for (const width of [360, 768, 1440]) {
  test(`actual data journey at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("./");
    const section = page.locator("#data-journey");
    const input = section.locator(".journey-input"), output = section.locator(".journey-output");
    await section.scrollIntoViewIfNeeded();
    await expect(input.locator("tbody tr")).toHaveCount(demo.raw.claim_lines.length);
    await expect(output.locator("tbody tr")).toHaveCount(demo.gold.facts.length);
    await expect(output).toContainText("135.99");
    await expect(input).toContainText("·80053·");
    await expect(input.locator(".journey-flag")).not.toHaveCount(0);
    const plain = input.locator("tbody td:not(.journey-flag)").first();
    await expect(plain).toHaveCSS("color", "rgb(0, 0, 0)");
    await expect(plain).toHaveCSS("background-color", "rgb(255, 255, 255)");
    for (const side of ["top", "right", "bottom", "left"]) {
      await expect(plain).toHaveCSS(`border-${side}-color`, "rgb(0, 0, 0)");
      await expect(plain).toHaveCSS(`border-${side}-width`, "1px");
    }
    await expect(input.locator(".journey-flag").first()).toHaveCSS("color", "rgb(141, 33, 27)");
    for (const file of ["claims", "members", "providers"] as const) {
      await input.getByRole("button", { name: new RegExp(`^${file}\\.csv`) }).click();
      await expect(input.locator("tbody tr")).toHaveCount(demo.raw[file].length);
    }
    await section.getByRole("button", { name: /02 · Bronze/ }).click();
    await expect(input).toContainText("20251231");
    await section.getByRole("button", { name: /03 · Silver/ }).click();
    await expect(input).toContainText("OUTSIDE COVERAGE");
    await expect(input).toContainText("INVALID NPI");
    await expect(input).toContainText("UNKNOWN MEMBER");
    await input.getByRole("button", { name: "Typed events" }).click();
    await expect(input.locator("tbody tr")).toHaveCount(demo.silver.events.length);
    await expect(input).not.toContainText("·80053·");
    await section.getByRole("button", { name: /04 · Gold/ }).click();
    await expect(input).toContainText("109.98");
    await output.getByRole("button", { name: "Monthly report" }).click();
    await expect(output.locator("tbody tr")).toHaveCount(3);
    await expect(output).toContainText("223.34");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await output.getByRole("button", { name: "Claim-line facts" }).click();
    await section.getByRole("button", { name: /01 · Raw files/ }).click();
    await input.getByRole("button", { name: /^claim_lines\.csv/ }).click();
    await section.screenshot({ path: `shots/journey-${width}.png`, animations: "disabled" });
  });
}
