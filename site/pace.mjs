import { chromium } from "@playwright/test";
const b = await chromium.launch();
for (const [w, h, slow] of [[1440, 900, 1], [390, 660, 1], [390, 660, 4]]) {
  const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: w < 700 ? 3 : 1 });
  const cdp = await p.context().newCDPSession(p);
  await p.goto(process.argv[2]);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: slow });
  await p.locator(".dots-stage").scrollIntoViewIfNeeded();
  await p.waitForSelector(".dots-stage[data-ready]");
  const r = await p.evaluate(async () => {
    const gaps = []; let last = 0; const t0 = performance.now();
    await new Promise((done) => { const f = (n) => { if (last) gaps.push(n - last); last = n; n - t0 < 9000 ? requestAnimationFrame(f) : done(); }; requestAnimationFrame(f); });
    const s = document.querySelector(".dots-stage"), cost = [];
    for (let i = 0; i < 684; i++) { const a = performance.now(); s.dispatchEvent(new CustomEvent("dots:seek", { detail: { t: i / 60 } })); s.querySelector("svg").getBBox(); cost.push(performance.now() - a); }
    const q = (v, k) => [...v].sort((a, b) => a - b)[Math.floor(v.length * k)].toFixed(2);
    return { fps: (1000 / (gaps.reduce((a, b) => a + b) / gaps.length)).toFixed(1), late: gaps.filter((g) => g > 25).length, frames: gaps.length, gap95: q(gaps, .95), cost50: q(cost, .5), cost95: q(cost, .95), cost99: q(cost, .99) };
  });
  console.log("PACE", w, "slowdown", slow, JSON.stringify(r));
}
await b.close();
