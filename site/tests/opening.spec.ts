import { test } from "@playwright/test";
for (const v of [{ n: "laptop", width: 1440, height: 900 }, { n: "phone", width: 390, height: 660 }]) {
  test(`record ${v.n}`, async ({ browser }) => {
    const size = { width: v.width, height: v.height };
    const c = await browser.newContext({ viewport: size, recordVideo: { dir: "shots/raw", size } });
    const p = await c.newPage();
    await p.goto("./");
    await p.waitForTimeout(4000);
    await c.close();
    await p.video()!.saveAs(`shots/opening-${v.n}.webm`);
  });
}
