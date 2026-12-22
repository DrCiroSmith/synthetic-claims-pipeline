"use client";

import dynamic from "next/dynamic";
import { motion, useReducedMotion } from "framer-motion";
import { Component, useEffect, useRef, useState, type ReactNode } from "react";
import { REPO } from "./asset";

const Medallions = dynamic(() => import("./Medallions"), { ssr: false });

/** Keeps a 3D failure from taking the whole page down. */
class Guard extends Component<{ children: ReactNode }, { broken: boolean }> {
  state = { broken: false };
  static getDerivedStateFromError() {
    return { broken: true };
  }
  render() {
    return this.state.broken ? null : this.props.children;
  }
}

const ease = [0.22, 1, 0.36, 1] as const;

export default function Hero() {
  const reduce = useReducedMotion();
  const stage = useRef<HTMLDivElement>(null);
  const [show3d, setShow3d] = useState(false);

  // Load three.js only once the stage is near the viewport.
  useEffect(() => {
    const el = stage.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          setShow3d(true);
          io.disconnect();
        }
      },
      { rootMargin: "200px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  const rise = (delay: number) =>
    reduce
      ? {}
      : {
          initial: { opacity: 0, y: 28 },
          animate: { opacity: 1, y: 0 },
          transition: { duration: 1.1, ease, delay },
        };

  return (
    <section id="top" className="mx-auto max-w-7xl px-6 pb-24 pt-24 md:px-10 md:pt-32">
      <motion.p {...rise(0)} className="text-xs uppercase tracking-[0.28em] text-muted">
        Healthcare data engineering, built on synthetic data
      </motion.p>
      <motion.h1
        {...rise(0.08)}
        className="mt-8 max-w-[14ch] font-display text-[clamp(3.5rem,10.5vw,10rem)] font-light leading-[0.92] tracking-[-0.03em]"
      >
        Messy claims in. <em className="font-normal italic">Reconciled</em> gold out.
      </motion.h1>
      <div className="mt-12 grid gap-10 md:grid-cols-12">
        <motion.p {...rise(0.2)} className="text-lg leading-relaxed text-muted md:col-span-6 md:text-xl">
          An end to end claims pipeline: MinIO landing, a PostgreSQL bronze, silver and gold medallion, dbt models,
          and an Airflow DAG ready to schedule it. dbt tests and pytest check every layer in CI, and the money adds up to the cent.
        </motion.p>
        <motion.div {...rise(0.3)} className="flex flex-wrap items-start gap-4 md:col-span-5 md:col-start-8 md:justify-end">
          <a
            href={REPO}
            className="rounded-full bg-ink px-7 py-3.5 text-cream transition-opacity hover:opacity-85"
          >
            View the code
          </a>
          <a
            href="#tour"
            className="rounded-full border border-ink/25 px-7 py-3.5 transition-colors hover:border-ink"
          >
            Watch the 12 second tour
          </a>
        </motion.div>
      </div>
      <motion.div
        ref={stage}
        {...(reduce ? {} : { initial: { opacity: 0 }, animate: { opacity: 1 }, transition: { duration: 1.6, delay: 0.45 } })}
        className="mt-24 aspect-[16/7] w-full border-y border-rule"
      >
        {show3d ? (
          <Guard>
            <Medallions />
          </Guard>
        ) : null}
      </motion.div>
      <ol className="mt-6 grid grid-cols-3 text-center text-xs uppercase tracking-[0.24em] text-muted">
        <li>Bronze: raw</li>
        <li>Silver: validated</li>
        <li>Gold: reconciled</li>
      </ol>
    </section>
  );
}
