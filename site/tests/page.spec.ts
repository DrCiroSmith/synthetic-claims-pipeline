import { expect, test, type Page } from "@playwright/test";
import figures from "../figures/page.json";

const WIDTHS = [
  { name: "phone-360", width: 360, height: 640 },
  { name: "phone-390", width: 390, height: 660 },
  { name: "tablet-768", width: 768, height: 1024 },
  { name: "laptop-1280", width: 1280, height: 680 },
  { name: "laptop-1440", width: 1440, height: 900 },
];
const settle = (page: Page) => page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished)));

for (const v of WIDTHS) {
  test.describe(v.name, () => {
    test.use({ viewport: { width: v.width, height: v.height } });

    test("headline, synthetic line and both totals show at once, before any movement ends", async ({ page }) => {
      await page.addInitScript(() => addEventListener("animationstart", () => document.getAnimations().forEach((a) => a.pause())));
      await page.goto("./", { waitUntil: "domcontentloaded" });
      const inView = [
        page.getByRole("heading", { level: 1 }),
        page.getByText("Synthetic data demonstration"),
        page.locator(".before"),
        page.locator(".after"),
      ];
      for (const el of inView) {
        await expect(el).toBeVisible();
        const b = (await el.boundingBox())!;
        expect(b.y, "top edge").toBeGreaterThanOrEqual(0);
        expect(b.y + b.height, "bottom edge").toBeLessThanOrEqual(v.height);
      }
      await expect(page.locator(".before")).toContainText("$377.34");
      await expect(page.locator(".after")).toContainText("$165.29");
      await expect(page.locator(".after")).toContainText(/six\srow\sexample/);
      // The full run's total: under the headline on phones, in the results row elsewhere.
      const total = page.getByText("$2,937,227.30").filter({ visible: true }).first();
      await expect(total).toBeVisible();
      if (v.width < 700) expect((await total.boundingBox())!.y).toBeLessThan((await page.locator(".sheet").boundingBox())!.y);
      await page.screenshot({ path: `shots/${v.name}-start.png` });
    });

    test("fits the screen, readable text, large enough targets", async ({ page }) => {
      await page.goto("./");
      await settle(page);
      await page.evaluate(() => Promise.all([...document.images].map((i) => ((i.loading = "eager"), i.decode()))));
      await page.waitForLoadState("networkidle");
      await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
      await page.screenshot({ path: `shots/${v.name}-top.png` });
      await page.screenshot({ path: `shots/${v.name}-full.png`, fullPage: true });
      await page.locator(".dots-stage").scrollIntoViewIfNeeded();
      const drawn = await page.locator(".dots-stage").evaluate(async (stage) => {
        // Every word drawn on the stage must stay inside it and be large enough to read, at any moment.
        const bad = new Set<string>();
        while (!("ready" in (stage as HTMLElement).dataset)) await new Promise((r) => setTimeout(r, 50));
        const box = stage.getBoundingClientRect();
        for (let t = 1.2; t <= 11.4; t += 0.2) {
          stage.dispatchEvent(new CustomEvent("dots:seek", { detail: { t } }));
          const unit = box.width / stage.querySelector("svg")!.viewBox.baseVal.width;
          for (const el of stage.querySelectorAll("text")) {
            if (!el.textContent || el.closest('[opacity="0"]')) continue;
            const r = el.getBoundingClientRect();
            if (r.width < 1) continue;
            if (r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 12) bad.add(`outside: ${el.textContent}`);
            if (parseFloat(el.getAttribute("font-size")!) * unit < 14) bad.add(`small: ${el.textContent}`);
          }
        }
        return [...bad];
      });
      expect(drawn).toEqual([]);
      for (const t of [4.2, 11.4]) {
        await page.locator(".dots-stage").evaluate((el, t) => {
          el.scrollIntoView({ block: "center", behavior: "instant" });
          el.dispatchEvent(new CustomEvent("dots:seek", { detail: { t } }));
        }, t);
        await page.screenshot({ path: `shots/${v.name}-animation-${t}.png` });
      }
      const found = await page.evaluate(() => {
        document.querySelectorAll(".pen").forEach((e) => e.remove()); // drawn lines overhang the figures on purpose
        const small: string[] = [];
        const cut: string[] = [];
        const tiny: string[] = [];
        for (const el of document.querySelectorAll<HTMLElement>("p, li, td, th, dt, dd, figcaption, caption, a, button, h1, h2, h3, pre, strong")) {
          if (el.closest(".sr-only") || el.classList.contains("skip") || !el.offsetParent) continue;
          const words = el.textContent!.trim().slice(0, 40);
          if (parseFloat(getComputedStyle(el).fontSize) < 16) small.push(words);
          const r = el.getBoundingClientRect();
          if (r.right > innerWidth + 1 || r.left < -1 || el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).display !== "inline") cut.push(words);
        }
        for (const el of document.querySelectorAll<HTMLElement>("a, button")) {
          if (el.classList.contains("skip") || el.closest("p")) continue; // links inside a sentence are exempt
          const r = el.getBoundingClientRect();
          if (r.width < 44 || r.height < 44) tiny.push(`${el.textContent} ${r.width}x${r.height}`);
        }
        const wide = [...document.querySelectorAll("body *")].filter((e) => e.getBoundingClientRect().right > innerWidth + 0.5).map((e) => `${e.tagName}.${e.getAttribute("class")} ${e.getBoundingClientRect().right}`);
        if (document.documentElement.scrollWidth > innerWidth) wide.push(`page ${document.documentElement.scrollWidth}`);
        return { small, cut, tiny, sideways: document.documentElement.scrollWidth > innerWidth ? wide : [] };
      });
      expect(found.sideways).toEqual([]);
      expect(found.small).toEqual([]);
      expect(found.cut).toEqual([]);
      expect(found.tiny).toEqual([]);
    });
  });
}

test("text contrast is at least 4.5 to 1", async ({ page }) => {
  await page.goto("./");
  await settle(page);
  await page.locator(".dots-stage").scrollIntoViewIfNeeded();
  await expect(page.locator(".dots-stage")).toHaveAttribute("data-ready", "");
  const low = await page.evaluate(() => {
    const rgb = (c: string) => c.match(/[\d.]+/g)!.map(Number);
    const lum = (c: number[]) => {
      const [r, g, b] = c.map((v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const out = new Set<string>();
    const stage = document.querySelector(".dots-stage")!;
    // The whole page, then the animation at every half second.
    for (let t = 0; t <= 11.5; t += 0.5) {
      stage.dispatchEvent(new CustomEvent("dots:seek", { detail: { t } }));
      for (const el of (t ? stage : document).querySelectorAll<HTMLElement>(t ? "text" : "main *, footer *")) {
        if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim())) continue;
        let bg: HTMLElement | null = el;
        while (bg && (rgb(getComputedStyle(bg).backgroundColor)[3] ?? 1) === 0) bg = bg.parentElement;
        // An amount written on a filled dot has that dot behind it.
        const dot = el instanceof SVGElement && el.tagName === "text" && el.parentElement!.querySelector(":scope > circle[r]:not([fill=none])");
        const back = lum(rgb(dot ? getComputedStyle(dot).fill : bg ? getComputedStyle(bg).backgroundColor : "rgb(255,255,255)").slice(0, 3));
        const style = getComputedStyle(el);
        const front = lum(rgb(el instanceof SVGElement ? style.fill : style.color).slice(0, 3));
        const ratio = (Math.max(back, front) + 0.05) / (Math.min(back, front) + 0.05);
        if (ratio < 4.5) out.add(`${ratio.toFixed(2)} ${el.textContent!.trim().slice(0, 30)}`);
      }
    }
    return [...out];
  });
  expect(low).toEqual([]);
});

test("the payment walk settles to the correct total, then starts over", async ({ page }) => {
  await page.goto("./");
  const total = page.locator(".walk-total");
  await expect(total).toContainText(`$${figures.claimLine.arrived}`);
  await page.locator(".walk").scrollIntoViewIfNeeded();
  await expect(total).toContainText(`$${figures.claimLine.correct}`);
  await expect(page.locator(".walk ol li.on")).toHaveCount(3);
  await page.locator(".walk").screenshot({ path: "shots/walk-done.png" });
  await expect(total).toContainText(`$${figures.claimLine.arrived}`);
  await expect(page.locator(".walk button, .dots button")).toHaveCount(0);
});

test("the payments animation: every total on the way is right, and it loops while in view", async ({ page }) => {
  await page.goto("./");
  const stage = page.locator(".dots-stage");
  await stage.scrollIntoViewIfNeeded();
  await expect(stage).toHaveAttribute("data-state", "playing");
  // It reaches the right total, holds, then starts over: the bar fills and empties again.
  const filled = () => page.locator(".dots-loop span").evaluate((el) => new DOMMatrix(getComputedStyle(el).transform).a);
  await expect.poll(filled, { timeout: 20000, intervals: [100] }).toBeGreaterThan(0.9);
  await expect(stage).toContainText("Correct total");
  await expect.poll(filled, { timeout: 5000, intervals: [100] }).toBeLessThan(0.3);
  // Out of view it stops.
  await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
  await expect(stage).toHaveAttribute("data-state", "paused");
  const at = (t: number) =>
    stage.evaluate((el, t) => {
      el.dispatchEvent(new CustomEvent("dots:seek", { detail: { t } }));
      return el.textContent!;
    }, t);
  // Six signed records in, the copy out, a payment and its reversal cancel, one held.
  for (const [t, total] of [[2.4, "$377.34"], [4.8, "$205.56"], [6.1, "$205.56"], [6.4, "$205.56"], [6.9, "$205.56"], [9, "$165.29"], [11.4, "$165.29"]] as const)
    expect(await at(t), `${t} seconds`).toContain(total);
  expect(await at(11.4)).toContain("Correct total");
});

test("reduced motion: nothing moves and both animations show their end", async ({ browser }) => {
  const page = await browser.newPage({ reducedMotion: "reduce", viewport: { width: 390, height: 660 } });
  await page.goto("./");
  expect(await page.evaluate(() => document.getAnimations().length)).toBe(0);
  await page.locator(".dots-stage").scrollIntoViewIfNeeded();
  await expect(page.locator(".dots-stage")).toContainText("Only two belong in the total.");
  await page.locator(".walk").scrollIntoViewIfNeeded();
  await expect(page.locator(".walk ol li.on")).toHaveCount(3);
  await expect(page.locator(".walk-total")).toContainText(`$${figures.claimLine.correct}`);
  await expect(page.locator(".loop").first()).toBeHidden();
  expect(await page.evaluate(() => document.getAnimations().length)).toBe(0);
});

test("simulated mid range phone: fast, steady, and no film loaded", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 660 });
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const asked: string[] = [];
  page.on("request", (r) => asked.push(r.url()));
  page.on("response", (r) => r.status() >= 400 && errors.push(`${r.status()} ${r.url()}`));
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: 204800, uploadThroughput: 96000 });
  await page.addInitScript(() => {
    Object.assign(window, { lcp: 0, cls: 0 });
    new PerformanceObserver((l) => l.getEntries().forEach((e) => ((window as any).lcp = e.startTime))).observe({ type: "largest-contentful-paint", buffered: true });
    new PerformanceObserver((l) => l.getEntries().forEach((e: any) => ((window as any).cls += e.hadRecentInput ? 0 : e.value))).observe({ type: "layout-shift", buffered: true });
  });
  await page.addInitScript(() => {
    (window as any).moved = [];
    new PerformanceObserver((l) => l.getEntries().forEach((e: any) => e.sources.forEach((x: any) => (window as any).moved.push(`${Math.round(e.startTime)}ms ${x.node?.className || x.node?.nodeName} ${x.previousRect.y}>${x.currentRect.y}`)))).observe({ type: "layout-shift", buffered: true });
  });
  await page.goto("./", { waitUntil: "networkidle" });
  await page.waitForTimeout(2500);
  const m = await page.evaluate(() => ({ lcp: (window as any).lcp, cls: (window as any).cls, kb: performance.getEntriesByType("resource").reduce((s, r: any) => s + r.transferSize, 0) / 1024 }));
  console.log(`main content ${Math.round(m.lcp)} ms, layout shift ${m.cls.toFixed(3)}, ${Math.round(m.kb)} KB loaded`, await page.evaluate(() => (window as any).moved));
  expect(m.lcp).toBeGreaterThan(0);
  expect(m.lcp).toBeLessThan(2500);
  expect(m.cls).toBeLessThanOrEqual(0.1);
  expect(asked.filter((u) => u.endsWith(".mp4"))).toEqual([]);
  expect(errors).toEqual([]);
});

test("picture for link previews", async ({ page }) => {
  await page.setViewportSize({ width: 1200, height: 627 });
  await page.goto("./");
  await page.locator(".dots-stage").scrollIntoViewIfNeeded();
  await expect(page.locator(".dots-stage")).toHaveAttribute("data-ready", "");
  await page.locator(".dots-stage").evaluate((el) => {
    el.style.cssText = "position: fixed; inset: 0; z-index: 9; width: 100vw; height: 100vh; margin: 0; max-width: none; aspect-ratio: auto";
    el.dispatchEvent(new CustomEvent("dots:seek", { detail: { t: 0, layout: "wide", summary: true } }));
  });
  await page.screenshot({ path: "shots/og.jpg", type: "jpeg", quality: 90 });
});
