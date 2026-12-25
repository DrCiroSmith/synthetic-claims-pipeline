"use client";

import { useEffect, useRef, useState } from "react";
import page, { day, money } from "./figures";
import Pen from "./Pen";

const STEPS = [
  "The second row is an exact copy of the first, so it is dropped.",
  "The payment was taken back, so the two cancel out.",
  "The corrected payment is what is left.",
];
const PAUSE = 1300;

/** One claim line settled in three steps. It starts only when someone asks for it. */
export default function Walk() {
  const rows = page.sample.rows.filter((r) => r.claim === "C0009153");
  const [step, setStep] = useState(0);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const done = step === STEPS.length;

  useEffect(() => {
    if (step > 0 && !done) timer.current = setTimeout(() => setStep(step + 1), PAUSE);
    return () => {
      if (timer.current) clearTimeout(timer.current);
    };
  }, [step, done]);

  const start = () => {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setStep(done ? 0 : still ? STEPS.length : 1);
  };

  const state = (i: number) => {
    if (i === 1 && step >= 1) return "dropped";
    if ((i === 0 || i === 2) && step >= 2) return "cancelled";
    if (i === 3 && step >= 3) return "kept";
    return "";
  };

  return (
    <section id="walk" className="walk" aria-labelledby="walk-title">
      <div className="walk-text">
        <h2 id="walk-title">Follow one payment from four rows to one.</h2>
        <ol>
          {STEPS.map((s, i) => (
            <li key={s} className={step > i ? "on" : ""}>
              {s}
            </li>
          ))}
        </ol>
        <button type="button" onClick={start} disabled={step > 0 && !done}>
          {done ? "Start again" : "Work it out"}
        </button>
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
        <p className={`walk-total ${step >= 1 ? "right" : ""}`} aria-live="polite">
          <span>{step >= 1 ? "Correct total" : "Added up as it arrived"}</span>
          <strong>{money(step >= 1 ? page.claimLine.correct : page.claimLine.arrived)}</strong>
        </p>
      </div>
    </section>
  );
}
