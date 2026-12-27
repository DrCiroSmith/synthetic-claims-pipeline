import page, { money } from "../figures";

/*
  Six payment records and the total they give. render(t) paints any moment, so the page, the video
  and the thumbnail all come from this file. The six amounts and both totals are the ones in
  page.json, which CI checks against the pipeline's tables.

  A dot's area follows its amount. The payment that was taken back is a negative record, drawn as an
  empty ring that fits its payment exactly. The running total adds the signed amounts, so the ring
  and its payment leave it unchanged when they cancel.
*/

export type LayoutName = "wide" | "tall";
export const DURATION = 11.4;

const INK = "#14211b";
const MUTED = "#4c5b53";
const RED = "#b3261e";
const GREEN = "#1f5a43";
const WHITE = "#ffffff";
const GREY = "#5f6e66";

const paid = page.sample.rows.map((r) => Number(r.paid));
const arrived = Number(page.sample.arrived);
const correct = Number(page.sample.correct);
/** The six records in order: kept, paid, sent twice, taken back, corrected, held. */
const [KEPT, FIRST, TWIN, RING, FIXED, HELD] = [0, 1, 2, 3, 4, 5];

const LAYOUTS = {
  wide: {
    w: 1600, h: 900, k: 9.1, text: 0.37, least: 28,
    spots: [[132, 408], [352, 408], [640, 408], [928, 408], [1210, 408], [1436, 408]],
    end: [[132, 408], [372, 408]], plus: 224,
    cap: { y: 106, size: 62, lead: 74 }, x: 80, tag: { x: 1520, y: 100, anchor: "end", size: 30 },
    note: { size: 34, gap: 42 }, sum: { label: 646, y: 782, size: 146, labelSize: 40 },
    goal: { x: 900, y: 782, size: 92 }, final: 146, lift: 0,
  },
  tall: {
    w: 900, h: 1125, k: 10.3, text: 0.37, least: 37,
    spots: [[108, 392], [334, 392], [656, 392], [190, 726], [500, 726], [752, 726]],
    end: [[108, 540], [350, 540]], plus: 197,
    cap: { y: 92, size: 52, lead: 64 }, x: 48, tag: { x: 852, y: 1096, anchor: "end", size: 38 },
    note: { size: 38, gap: 42 }, sum: { label: 938, y: 1052, size: 120, labelSize: 40 },
    goal: { x: 580, y: 1036, size: 74 }, final: 84, lift: 18,
  },
} as const;

type Lines = readonly string[];
const CAPTIONS: { from: number; to: number; wide: Lines; tall: Lines }[] = [
  { from: 0.1, to: 2.75, wide: ["Six payment records come in.", "Added up, they give the wrong total."], tall: ["Six payment records come in.", "Added up, they give", "the wrong total."] },
  { from: 2.85, to: 4.85, wide: ["This one was sent twice.", "The copy comes out."], tall: ["This one was sent twice.", "The copy comes out."] },
  { from: 4.95, to: 7.05, wide: ["This one was paid, then taken back.", "They cancel out, so the total stays the same."], tall: ["This one was paid, then", "taken back. They cancel out,", "so the total stays the same."] },
  { from: 7.15, to: 9.15, wide: ["This patient had no coverage that day.", "The payment waits for review."], tall: ["This patient had no coverage", "that day. The payment", "waits for review."] },
  { from: 9.25, to: 99, wide: ["Now the total is right."], tall: ["Now the total is right."] },
];
const SUMMARY = { wide: ["Six payment records came in.", "Only two belong in the total."], tall: ["Six payment records came in.", "Only two belong in the total."] };

const clamp = (v: number) => Math.min(1, Math.max(0, v));
const seg = (t: number, a: number, b: number) => clamp((t - a) / (b - a));
const inOut = (v: number) => (v < 0.5 ? 4 * v * v * v : 1 - (-2 * v + 2) ** 3 / 2);
const out = (v: number) => 1 - (1 - v) ** 3;
const back = (v: number) => (v <= 0 ? 0 : 1 + 2.2 * (v - 1) ** 3 + 1.2 * (v - 1) ** 2);
const mix = (a: number, b: number, v: number) => a + (b - a) * v;

/** The signed running total at any moment. The tests read it at each step. */
export function totalAt(t: number) {
  let value = 0;
  paid.forEach((v, i) => (value += v * inOut(seg(t, 0.75 + i * 0.2, 1.0 + i * 0.2))));
  value -= paid[TWIN] * inOut(seg(t, 4.0, 4.5));
  value -= (paid[FIRST] + paid[RING]) * inOut(seg(t, 6.2, 6.6));
  value -= paid[HELD] * inOut(seg(t, 8.0, 8.5));
  return value;
}

export function createScene(stage: HTMLElement) {
  const SVG = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(SVG, "svg");
  stage.append(svg);
  let paint: (t: number) => void = () => {};

  const make = (tag: string, attributes: Record<string, string | number>, parent: Element = svg) => {
    const el = document.createElementNS(SVG, tag);
    for (const key in attributes) el.setAttribute(key, String(attributes[key]));
    parent.append(el);
    return el;
  };
  const text = (words: string, x: number, y: number, size: number, more: Record<string, string | number> = {}, parent?: Element) => {
    const el = make("text", { x, y, "font-size": size, fill: INK, ...more }, parent);
    el.textContent = words;
    return el;
  };
  // Touch the page only when a value has changed.
  const seen = new WeakMap<Element, Record<string, string>>();
  const set = (el: Element, key: string, value: string | number) => {
    const v = typeof value === "number" ? String(Math.round(value * 1000) / 1000) : value;
    const known = seen.get(el) ?? {};
    if (known[key] === v) return;
    known[key] = v;
    seen.set(el, known);
    if (key === "text") el.textContent = v;
    else el.setAttribute(key, v);
  };

  function lay(name: LayoutName, summary = false) {
    const L = LAYOUTS[name];
    svg.replaceChildren();
    svg.setAttribute("viewBox", `0 0 ${L.w} ${L.h}`);
    svg.setAttribute("preserveAspectRatio", "xMidYMin slice");
    const strong = { "font-weight": 600, "letter-spacing": "-0.02em" };
    const line = { fill: "none", "stroke-linecap": "round", pathLength: 1, "stroke-dasharray": 1 };

    const captions = (summary ? [{ from: -9, to: 99, ...SUMMARY }] : CAPTIONS).map((c) => {
      const g = make("g", { opacity: 0, ...strong });
      c[name].forEach((words, i) => text(words, L.x, L.cap.y + i * L.cap.lead, L.cap.size, {}, g));
      return { ...c, g };
    });
    text("Synthetic data", L.tag.x, L.tag.y, L.tag.size, { fill: MUTED, "text-anchor": L.tag.anchor });

    const order = [KEPT, FIRST, TWIN, FIXED, HELD, RING];
    const dots = L.spots.map(([x, y], i) => ({ x, y, i, r: L.k * Math.sqrt(Math.abs(paid[i])), g: make("g", {}) }));
    order.forEach((i) => svg.append(dots[i].g));
    const drawn = dots.map((d) => {
      const ring = d.i === RING;
      const circle = make("circle", { r: ring ? d.r - 6 : d.r, fill: ring ? "none" : INK, stroke: INK, "stroke-width": ring ? 12 : 0 }, d.g);
      const size = Math.max(L.least, d.r * L.text);
      const words = `${ring ? "\u2212" : ""}$${Math.abs(paid[d.i]).toFixed(2)}`;
      // A small dot has its amount below it, where there is room to read it.
      const small = d.r < 80;
      const below = d.y + d.r + L.note.gap + (d.i === HELD ? 16 : 0);
      const label = small
        ? text(words, d.x, below, L.note.size, { "text-anchor": "middle", "font-weight": 600 })
        : text(words, 0, size * 0.35 - (summary ? 12 : 0), size, { fill: ring ? INK : WHITE, "text-anchor": "middle", "font-weight": 600 }, d.g);
      const note = (word: string, fill: string) =>
        small
          ? text(word, d.x, below + L.note.size * 1.15, L.note.size, { fill, "text-anchor": "middle", "font-weight": 600 })
          : text(word, 0, size * 0.35 + 46, L.note.size, { fill: ring ? MUTED : WHITE, "text-anchor": "middle", "font-weight": 500 }, d.g);
      return { ...d, circle, label, note };
    });
    const twin = drawn[TWIN];
    const held = drawn[HELD];
    const cross = make("path", { d: `M${-twin.r * 1.14} ${twin.r * 0.2}C${-twin.r * 0.3} ${twin.r * 0.06} ${twin.r * 0.2} ${-twin.r * 0.12} ${twin.r * 1.16} ${-twin.r * 0.34}`, stroke: INK, "stroke-width": 9, ...line });
    const around = make("circle", { r: held.r + 18, stroke: RED, "stroke-width": 7, transform: `translate(${held.x} ${held.y}) rotate(-80)`, ...line });
    const twice = twin.note("sent twice", RED);
    const review = held.note("for review", RED);
    const plus = text("+", L.plus, L.end[0][1] + 30, 92, { "text-anchor": "middle", "font-weight": 500 });

    const sumLabel = text("", L.x, L.sum.label, L.sum.labelSize, { "font-weight": 500 });
    const sum = text("", L.x - 6, L.sum.y, L.sum.size, { "font-weight": 600, "letter-spacing": "-0.045em" });
    const goal = make("g", {});
    // The summary sits a little higher on phones, clear of the synthetic data label.
    const base = L.sum.y - (summary ? L.lift : 0);
    const S = summary ? { x: L.goal.x, size: L.final } : L.goal;
    // In the summary the two totals change places in weight: the wrong one small, the right one large.
    const labelY = summary ? base - L.final * 0.75 - 26 : L.sum.label;
    text(summary ? "Correct total" : "It should be", S.x, labelY, L.sum.labelSize, { fill: GREEN, "font-weight": 500 }, goal);
    text(money(correct), S.x - 4, summary ? base : L.goal.y, S.size, { fill: GREEN, "font-weight": 600, "letter-spacing": "-0.04em" }, goal);
    const long = (summary ? S.size : L.sum.size) * 3.5;
    const under = make("path", { d: `M${summary ? S.x : L.x} ${base + 24}c${long * 0.25} -8 ${long * 0.5} -4 ${long} -9`, stroke: GREEN, "stroke-width": 10, ...line });

    const place = (d: (typeof drawn)[number], x: number, y: number, scale: number, turn = 0) =>
      set(d.g, "transform", `translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${turn.toFixed(2)}) scale(${Math.max(0, scale).toFixed(4)})`);

    if (summary) {
      drawn.forEach((d) => place(d, d.x, d.y, 1));
      set(twin.circle, "fill", RED);
      set(held.circle, "fill", RED);
      set(cross, "transform", `translate(${twin.x} ${twin.y - 12})`);
      for (const el of [cross, around, under]) set(el, "stroke-dashoffset", 0);
      set(drawn[FIRST].circle, "fill", GREY);
      set(drawn[RING].circle, "stroke", GREY);
      set(drawn[RING].label, "fill", MUTED);
      drawn[FIRST].note("paid", WHITE);
      drawn[RING].note("taken back", MUTED);
      for (const i of [KEPT, FIXED]) drawn[i].note("counts", GREEN);
      set(plus, "opacity", 0);
      set(captions[0].g, "opacity", 1);
      set(sumLabel, "text", "Added up as they arrived");
      set(sum, "text", money(arrived));
      const less = L.final * 0.66;
      set(sum, "font-size", less);
      set(sum, "y", base);
      set(sumLabel, "y", base - less * 0.75 - 24);
      for (const el of [sumLabel, sum]) set(el, "fill", RED);
      make("path", { d: `M${L.x - 8} ${base - less * 0.2}c${less} -14 ${less * 2} -20 ${less * 3.75} -${less * 0.3}`, stroke: RED, "stroke-width": 8, ...line, "stroke-dasharray": "none" });
      paint = () => {};
      return;
    }

    paint = (t) => {
      for (const c of captions) {
        set(c.g, "opacity", out(seg(t, c.from, c.from + 0.3)) * (1 - seg(t, c.to - 0.05, c.to + 0.1)));
        set(c.g, "transform", `translate(0 ${mix(14, 0, out(seg(t, c.from, c.from + 0.4))).toFixed(2)})`);
      }
      const settle = inOut(seg(t, 9.2, 9.9));
      for (const d of drawn) {
        // They roll in from the left and come to rest upright.
        const roll = out(seg(t, d.i * 0.09, 0.95 + d.i * 0.09));
        const from = -d.r - 60 - (5 - d.i) * 60;
        let x = mix(from, d.x, roll);
        let y: number = d.y;
        let scale = 1 + Math.sin(Math.PI * seg(t, 0.75 + d.i * 0.2, 1.1 + d.i * 0.2)) * 0.07;
        const turn = ((x - d.x) / d.r) * 57.3;
        if (d.i === TWIN) {
          const first = drawn[FIRST];
          // The copy slides over the first one to show they match, then comes back and goes.
          const over = inOut(seg(t, 3.0, 3.35)) * (1 - inOut(seg(t, 3.5, 3.8)));
          x = mix(x, first.x, over);
          y = mix(y, first.y, over);
          set(d.circle, "fill", t > 3.62 ? RED : INK);
          const go = seg(t, 4.35, 4.75);
          scale *= 1 - back(go);
          set(cross, "transform", `translate(${x.toFixed(2)} ${y.toFixed(2)}) scale(${Math.max(0, scale).toFixed(4)})`);
          set(cross, "stroke-dashoffset", 1 - inOut(seg(t, 3.85, 4.15)));
          set(cross, "opacity", t > 3.85 && go < 1 ? 1 : 0);
          set(twice, "opacity", seg(t, 3.75, 3.95) * (1 - seg(t, 4.35, 4.6)));
        }
        if (d.i === RING) {
          const first = drawn[FIRST];
          const slide = inOut(seg(t, 5.15, 5.85));
          x = mix(x, first.x, slide);
          y = mix(y, first.y, slide);
          const on = seg(t, 5.65, 5.85);
          set(d.circle, "stroke", on > 0.5 ? WHITE : INK);
          set(d.circle, "r", mix(d.r - 6, d.r - 20, out(on)));
          set(d.label, "opacity", 1 - seg(t, 5.4, 5.65));
        }
        if (d.i === RING || d.i === FIRST) scale *= 1 - back(seg(t, 6.2, 6.6));
        if (d.i === HELD) set(d.circle, "fill", t > 7.5 ? RED : INK);
        if (d.i === KEPT) {
          [x, y] = [mix(x, L.end[0][0], settle), mix(y, L.end[0][1], settle)];
          set(d.label, "y", y + d.r + L.note.gap);
        }
        if (d.i === KEPT || d.i === HELD) set(d.label, "opacity", seg(t, 0.75 + d.i * 0.2, 1 + d.i * 0.2));
        if (d.i === HELD) set(d.label, "fill", t > 7.5 ? RED : INK);
        if (d.i === FIXED) [x, y] = [mix(x, L.end[1][0], settle), mix(y, L.end[1][1], settle)];
        place(d, x, y, scale, turn);
      }
      set(around, "stroke-dashoffset", 1 - inOut(seg(t, 7.55, 8.05)));
      set(around, "opacity", t > 7.55 ? 1 : 0);
      set(review, "opacity", seg(t, 7.9, 8.1));
      set(plus, "opacity", seg(t, 9.75, 9.95));

      const right = t >= 9.25;
      const colour = t >= 8.5 ? GREEN : t > 1.95 ? RED : INK;
      set(sumLabel, "text", right ? "Correct total" : t > 4.0 ? "Total now" : "Added up as they arrive");
      set(sum, "text", money(totalAt(t)));
      for (const el of [sumLabel, sum]) set(el, "fill", colour);
      for (const el of [sumLabel, sum]) set(el, "opacity", seg(t, 0.5, 0.75));
      set(goal, "opacity", seg(t, 0.5, 0.75) * (1 - seg(t, 9.2, 9.4)));
      set(under, "stroke-dashoffset", 1 - inOut(seg(t, 9.6, 10.2)));
      set(under, "opacity", t > 9.6 ? 1 : 0);
    };
  }

  return { lay, render: (t: number) => paint(t), stop: () => svg.remove() };
}
