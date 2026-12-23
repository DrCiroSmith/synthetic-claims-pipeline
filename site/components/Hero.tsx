"use client";

import { motion, useReducedMotion } from "framer-motion";
import { asset, REPO } from "./asset";

const ease = [0.22, 1, 0.36, 1] as const;

const layers = [
  { key: "bronze", name: "Bronze", role: "raw" },
  { key: "silver", name: "Silver", role: "validated" },
  { key: "gold", name: "Gold", role: "reconciled" },
];

export default function Hero() {
  const reduce = useReducedMotion();

  const rise = (delay: number) =>
    reduce
      ? {}
      : {
          initial: { opacity: 0, y: 28 },
          animate: { opacity: 1, y: 0 },
          transition: { duration: 1.1, ease, delay },
        };

  return (
    <section id="top" className="mx-auto max-w-7xl px-6 pb-24 pt-20 md:px-10 md:pt-32">
      <motion.p {...rise(0)} className="text-xs uppercase tracking-[0.28em] text-muted">
        Healthcare data engineering, built on synthetic data
      </motion.p>
      <motion.h1
        {...rise(0.08)}
        className="mt-8 max-w-[14ch] text-balance font-display text-[clamp(3rem,10.5vw,10rem)] font-light leading-[0.94] tracking-[-0.03em]"
      >
        Messy claims in. <em className="font-normal italic">Reconciled</em> gold out.
      </motion.h1>
      <div className="mt-12 grid gap-10 lg:grid-cols-12">
        <motion.p {...rise(0.2)} className="max-w-2xl text-lg leading-relaxed text-muted lg:col-span-6 lg:text-xl">
          An end to end claims pipeline: MinIO landing, a PostgreSQL bronze, silver and gold medallion, dbt models,
          and an Airflow DAG ready to schedule it. dbt tests and pytest check every layer in CI, and the money adds up to the cent.
        </motion.p>
        <motion.div {...rise(0.3)} className="flex flex-wrap items-start gap-4 lg:col-span-5 lg:col-start-8 lg:justify-end">
          <a href={REPO} className="rounded-full bg-ink px-7 py-3.5 text-cream transition-opacity hover:opacity-85">
            View the code
          </a>
          <a href="#tour" className="rounded-full border border-ink/25 px-7 py-3.5 transition-colors hover:border-ink">
            Watch the 12 second tour
          </a>
        </motion.div>
      </div>
      <ol className="mt-24 grid grid-cols-3 border-y border-rule py-10 sm:py-16" aria-label="The three data layers">
        {layers.map((l, i) => (
          <li key={l.key} className="flex flex-col items-center text-center">
            <motion.img
              src={asset(`/media/coin-${l.key}.webp`)}
              alt=""
              width={520}
              height={520}
              className="h-auto w-[78%] max-w-[260px] drop-shadow-[0_18px_20px_rgba(28,24,20,0.18)]"
              {...(reduce
                ? {}
                : {
                    initial: { opacity: 0, y: 0 },
                    animate: { opacity: 1, y: [0, -6, 0] },
                    transition: {
                      opacity: { duration: 1.2, delay: 0.45 + i * 0.12 },
                      y: { duration: 6, delay: 1.2 + i * 0.6, repeat: Infinity, ease: "easeInOut" },
                    },
                  })}
            />
            <p className="mt-6 sm:mt-8">
              <span className="block font-display text-xl sm:text-2xl">{l.name}</span>
              <span className="mt-1 block text-sm text-muted">{l.role}</span>
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}
