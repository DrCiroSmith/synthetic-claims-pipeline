"use client";

import { useState } from "react";
import pmpm from "./pmpm.json";

/* Small multiples: one panel per plan, that plan in ink, the other two as quiet context.
   Every value comes from gold.mart_pmpm (synthetic data). Shared axis from $0 to $300. */

const W = 320;
const H = 170;
const PAD = { l: 34, r: 12, t: 12, b: 26 };
const Y0 = 0;
const Y1 = 300;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const x = (i: number) => PAD.l + (i * (W - PAD.l - PAD.r)) / 11;
const y = (v: number) => PAD.t + ((Y1 - v) * (H - PAD.t - PAD.b)) / (Y1 - Y0);
const path = (vals: number[]) => vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
const money = (v: number) => `$${v.toFixed(2)}`;

function Panel({ idx }: { idx: number }) {
  const s = pmpm.series[idx];
  const [hover, setHover] = useState<number | null>(null);
  const m = hover ?? 11;
  return (
    <figure className="min-w-0 border-t border-ink pt-5">
      <figcaption className="flex items-baseline justify-between gap-4">
        <span className="font-display text-2xl tracking-tight">{s.plan}</span>
        <span className="text-right">
          <span className="font-display text-3xl tabular-nums tracking-tight">{money(s.values[m])}</span>
          <span className="ml-2 text-sm text-muted">{MONTHS[m]}</span>
        </span>
      </figcaption>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="mt-4 block h-auto w-full overflow-visible"
        role="img"
        aria-label={`${s.plan} cost per member per month in 2025, from ${money(s.values[0])} in January to ${money(s.values[11])} in December`}
        onMouseLeave={() => setHover(null)}
      >
        {[0, 100, 200, 300].map((g) => (
          <g key={g}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(g)} y2={y(g)} stroke="var(--color-rule)" strokeWidth={1} />
            <text x={PAD.l - 6} y={y(g)} dy="0.32em" textAnchor="end" className="fill-muted text-[10px]">
              ${g}
            </text>
          </g>
        ))}
        {pmpm.series.map((o, j) =>
          j === idx ? null : (
            <path key={o.plan} d={path(o.values)} fill="none" stroke="#c9bfae" strokeWidth={1.5} strokeLinejoin="round" />
          ),
        )}
        <path d={path(s.values)} fill="none" stroke="var(--color-ink)" strokeWidth={2} strokeLinejoin="round" />
        {hover !== null && (
          <line x1={x(m)} x2={x(m)} y1={PAD.t} y2={H - PAD.b} stroke="var(--color-ink)" strokeOpacity={0.25} />
        )}
        <circle cx={x(m)} cy={y(s.values[m])} r={4} fill="var(--color-ink)" stroke="var(--color-paper)" strokeWidth={2} />
        {[0, 5, 11].map((i) => (
          <text key={i} x={x(i)} y={H - 6} textAnchor={i === 0 ? "start" : i === 11 ? "end" : "middle"} className="fill-muted text-[10px]">
            {MONTHS[i]}
          </text>
        ))}
        {MONTHS.map((_, i) => (
          <rect
            key={i}
            x={x(i) - (W - PAD.l - PAD.r) / 22}
            y={0}
            width={(W - PAD.l - PAD.r) / 11}
            height={H}
            fill="transparent"
            onMouseEnter={() => setHover(i)}
            onTouchStart={() => setHover(i)}
          />
        ))}
      </svg>
    </figure>
  );
}

export default function PmpmChart() {
  return (
    <div>
      <div className="grid gap-10 sm:grid-cols-3 sm:gap-8">
        {pmpm.series.map((s, i) => (
          <Panel key={s.plan} idx={i} />
        ))}
      </div>
      <table className="sr-only">
        <caption>Cost per member per month by plan type, 2025 (synthetic data)</caption>
        <thead>
          <tr>
            <th scope="col">Month</th>
            {pmpm.series.map((s) => (
              <th key={s.plan} scope="col">
                {s.plan}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {MONTHS.map((mo, i) => (
            <tr key={mo}>
              <th scope="row">{mo}</th>
              {pmpm.series.map((s) => (
                <td key={s.plan}>{money(s.values[i])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
