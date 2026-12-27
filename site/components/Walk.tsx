"use client";

import { useEffect, useRef, useState } from "react";
import page, { day, money } from "./figures";
import Pen from "./Pen";

const STEPS = [
  "The second row is an exact copy of the first, so it is dropped.",
  "The payment was taken back, so the two cancel out. The total stays the same.",
  "The corrected payment is what is left.",
];
const PAUSE = 1300;

const HOLD = 2600;
const CYCLE = STEPS.length * PAUSE + HOLD;
const lessMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** One claim line settled in three steps. It loops while in view; with less motion it shows the end. */
export default function Walk() {
  const rows = page.sample.rows.filter((r) => r.claim === "C0009153");
  const [step, setStep] = useState(0);
  const [inView, setInView] = useState(false);
  const box = useRef<HTMLElement>(null);
  const bar = useRef<HTMLSpanElement>(null);
  const done = step === STEPS.length;

  useEffect(() => {
    if (lessMotion()) {
      setStep(STEPS.length);
      return;
    }
    const seen = new IntersectionObserver(([e]) => setInView(e.isIntersecting), { threshold: 0.4 });
    seen.observe(box.current!);
    return () => seen.disconnect();
  }, []);

  useEffect(() => {
    if (lessMotion()) return;
    const fill = bar.current!;
    if (!inView) {
      // Hold the bar where it is while the walk is off screen.
      fill.style.transform = getComputedStyle(fill).transform;
      fill.style.transition = "none";
      return;
    }
    if (step === 0) {
      fill.style.transition = "none";
      fill.style.transform = "scaleX(0)";
      void fill.offsetWidth;
    }
    fill.style.transition = `transform ${done ? HOLD : PAUSE}ms linear`;
    fill.style.transform = `scaleX(${(done ? 1 : ((step + 1) * PAUSE) / CYCLE).toFixed(4)})`;
    const timer = setTimeout(() => setStep(done ? 0 : step + 1), done ? HOLD : PAUSE);
    return () => clearTimeout(timer);
  }, [step, done, inView]);

  const state = (i: number) => {
    if (i === 1 && step >= 1) return "dropped";
    if ((i === 0 || i === 2) && step >= 2) return "cancelled";
    if (i === 3 && step >= 3) return "kept";
    return "";
  };

  return (
    <section id="walk" ref={box} className="walk" aria-labelledby="walk-title">
      <div className="walk-text">
        <h2 id="walk-title">Follow one payment from four rows to one.</h2>
        <ol>
          {STEPS.map((s, i) => (
            <li key={s} className={step > i ? "on" : ""}>
              {s}
            </li>
          ))}
        </ol>
      </div>
      <div className="walk-sheet">
        <p className="walk-claim">Claim C0009153, line 1</p>
        <ul>
          {rows.map((r, i) => (
            <li key={i} className={state(i)}>
              <span className="date">{day(r.date)}</span>
              <span className="amount">
                {r.paid}
                {state(i) === "dropped" && <Pen kind="strike" />}
              </span>
              <span className="note">{r.note}</span>
            </li>
          ))}
        </ul>
        <p className={`walk-total ${step >= 1 ? "right" : ""}`}>
          <span>{step >= 1 ? "Correct total" : "Added up as it arrived"}</span>
          <strong>{money(step >= 1 ? page.claimLine.correct : page.claimLine.arrived)}</strong>
        </p>
        <div className="loop walk-loop" aria-hidden="true">
          <span ref={bar} />
        </div>
      </div>
    </section>
  );
}
