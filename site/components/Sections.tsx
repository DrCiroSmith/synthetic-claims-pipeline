import { asset, REPO } from "./asset";
import PmpmChart from "./PmpmChart";

function Heading({ kicker, title, id }: { kicker: string; title: string; id: string }) {
  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <p className="text-xs uppercase tracking-[0.28em] text-muted lg:col-span-3 lg:pt-3">{kicker}</p>
      <h2
        id={id}
        className="text-balance font-display text-[clamp(2.25rem,5.5vw,5rem)] font-light leading-[1.02] tracking-[-0.02em] lg:col-span-9"
      >
        {title}
      </h2>
    </div>
  );
}

const layers = [
  { name: "Bronze", tables: "bronze.claim_lines, claims, members, providers", note: "raw, exactly as landed" },
  { name: "Silver", tables: "silver.stg_claim_lines, int_claims_validated, int_claim_lines_netted", note: "typed, checked, deduplicated, netted" },
  { name: "Gold", tables: "gold.fct_claim_lines, mart_pmpm, rpt_data_quality", note: "facts and marts, reconciled to the cent" },
];

const features = [
  {
    title: "Reversals netted by key",
    body: "Each claim line carries its own key for the original, the reversal and the replacement, so net paid never double counts.",
  },
  {
    title: "NPI check digit, twice",
    body: "Provider IDs pass the Luhn check over the 80840 prefix, written in Python for the generator and as a SQL macro that dbt tests every row with.",
  },
  {
    title: "Quarantine with a reason",
    body: "Bad claims are held, not dropped: invalid NPI, unknown provider, unknown member or service outside coverage.",
  },
  {
    title: "Safe to rerun",
    body: "Each batch is logged in bronze. Loading the same batch again is skipped, so nothing is counted twice.",
  },
  {
    title: "Ready to schedule",
    body: "An Airflow DAG lays out generate, land in MinIO, load bronze, dbt run and dbt test. CI runs the pipeline on every push; the DAG itself has not been run yet.",
  },
];

export function Bento() {
  return (
    <section aria-labelledby="layers" className="border-t border-rule">
      <div className="mx-auto max-w-7xl px-6 py-24 md:px-10">
        <Heading kicker="01, What it does" title="Built like production. Run on synthetic data." id="layers" />
        <ul className="mt-24 grid grid-cols-1 gap-px border border-rule bg-rule md:auto-rows-[minmax(15rem,auto)] md:grid-cols-12">
          <li className="flex min-w-0 flex-col bg-paper p-8 md:col-span-8 md:row-span-2 md:p-10">
            <h3 className="font-display text-4xl tracking-tight md:text-5xl">A real medallion</h3>
            <dl className="my-10 grid gap-6">
              {layers.map((l) => (
                <div key={l.name} className="grid gap-1 border-t border-rule pt-4 sm:grid-cols-[7rem_1fr] sm:gap-6">
                  <dt className="font-display text-2xl">{l.name}</dt>
                  <dd className="min-w-0">
                    <span className="block break-words font-mono text-sm">{l.tables}</span>
                    <span className="mt-1 block text-sm text-muted">{l.note}</span>
                  </dd>
                </div>
              ))}
            </dl>
            <p className="mt-auto max-w-md text-lg leading-relaxed text-muted">
              Raw files land in MinIO and load to bronze untouched. Silver types, validates, deduplicates and nets
              reversals. Gold holds the claim line fact table and per member per month cost by line of business.
            </p>
          </li>
          {features.map((f) => (
            <li key={f.title} className="flex min-w-0 flex-col justify-between bg-paper p-8 md:col-span-4 md:p-10">
              <h3 className="font-display text-2xl tracking-tight">{f.title}</h3>
              <p className="mt-8 leading-relaxed text-muted">{f.body}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

const stats = [
  { value: "45,442", label: "claim lines landed in bronze" },
  { value: "242", label: "duplicate rows removed" },
  { value: "122", label: "claims quarantined, each with a reason" },
  { value: "71", label: "tests passing in CI: 48 dbt and 23 pytest" },
];

export function Proof() {
  return (
    <section aria-labelledby="proof" className="border-t border-rule">
      <div className="mx-auto max-w-7xl px-6 pt-24 md:px-10">
        <Heading kicker="02, Proof" title="Every number on this page comes from the pipeline's own run." id="proof" />
        <div className="mt-24 grid gap-12 lg:grid-cols-12">
          <div className="min-w-0 lg:col-span-7">
            <p className="font-display text-[clamp(3rem,8vw,7.5rem)] font-light leading-none tracking-[-0.03em]">
              $2,937,227.30
            </p>
            <p className="mt-6 max-w-md text-lg text-muted">
              Net paid for 2025 in one synthetic batch, reconciled to the cent across the fact table, silver and the PMPM mart.
              A dbt test fails the build if they ever drift apart.
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-x-8 gap-y-12 lg:col-span-5">
            {stats.map((s) => (
              <div key={s.label} className="flex flex-col border-t border-ink pt-4">
                <dt className="order-2 mt-2 text-sm leading-snug text-muted">{s.label}</dt>
                <dd className="order-1 font-display text-4xl tracking-tight">{s.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>

      <figure id="tour" className="mt-24 px-3 sm:px-5">
        <div className="mx-auto w-full max-w-[calc((100svh-7rem)*16/9)]">
          <video
            className="block aspect-video w-full bg-cream"
            src={asset("/media/tour.mp4")}
            poster={asset("/media/poster.jpg")}
            controls
            muted
            playsInline
            preload="none"
            aria-label="12 second animation of claims moving from bronze to silver to gold"
          />
          <figcaption className="mt-4 text-sm text-muted">
            The tour, rendered from the pipeline&apos;s own output. No sound.
          </figcaption>
        </div>
      </figure>

      <div className="mx-auto max-w-7xl px-6 py-24 md:px-10">
        <div className="grid gap-6 lg:grid-cols-12">
          <h3 className="text-balance font-display text-3xl tracking-tight lg:col-span-5 lg:text-4xl">
            Cost per member per month, 2025
          </h3>
          <p className="max-w-xl text-muted lg:col-span-6 lg:col-start-7">
            Paid amount per enrolled member, by plan type, from the PMPM mart. Each panel shows one plan in ink against the
            other two in grey. The axis starts at $0. Claim volume per member follows CMS 2023 spending per enrollee by payer. Synthetic data.
          </p>
        </div>
        <div className="mt-12">
          <PmpmChart />
        </div>
      </div>
    </section>
  );
}

const tiers = [
  {
    name: "Full stack",
    note: "Docker",
    body: "A compose file for MinIO, PostgreSQL, dbt and Airflow, with demo defaults built in. Not yet run end to end.",
    code: "cp .env.example .env   # optional\ndocker compose up -d --build",
  },
  {
    name: "Just PostgreSQL",
    note: "No Docker",
    body: "Generate a batch, load bronze, then run dbt build.",
    code: "pip install -r requirements.txt\npython -m pipeline.generate --out data/landing --batch-id 20251231\npython -m pipeline.load_bronze --src data/landing --batch-id 20251231",
    featured: true,
  },
  {
    name: "Every push",
    note: "GitHub Actions",
    body: "pytest, a fresh batch and a full dbt build against the runner's PostgreSQL.",
    code: "python -m pytest -q\ndbt build --profiles-dir .",
  },
];

export function RunIt() {
  return (
    <section aria-labelledby="run" className="border-t border-rule">
      <div className="mx-auto max-w-7xl px-6 py-24 md:px-10">
        <Heading kicker="03, Run it" title="Three ways in. All free, all open source." id="run" />
        <ul className="mt-24 grid grid-cols-1 gap-6 md:grid-cols-3">
          {tiers.map((t) => (
            <li
              key={t.name}
              className={`flex min-w-0 flex-col border p-8 ${t.featured ? "border-ink bg-ink text-cream" : "border-rule bg-paper"}`}
            >
              <p className={`text-xs uppercase tracking-[0.24em] ${t.featured ? "text-cream/70" : "text-muted"}`}>{t.note}</p>
              <h3 className="mt-6 font-display text-3xl tracking-tight">{t.name}</h3>
              <p className={`mt-4 leading-relaxed ${t.featured ? "text-cream/80" : "text-muted"}`}>{t.body}</p>
              <pre
                className={`mt-10 flex-1 whitespace-pre-wrap break-words p-4 font-mono text-xs leading-relaxed ${t.featured ? "bg-cream/10" : "bg-cream"}`}
              >
                <code>{t.code}</code>
              </pre>
            </li>
          ))}
        </ul>
        <div className="mt-24 flex flex-col items-start gap-8 border-t border-rule pt-24 md:flex-row md:items-end md:justify-between">
          <p className="max-w-[18ch] text-balance font-display text-[clamp(2.5rem,5vw,4.5rem)] font-light leading-[1] tracking-[-0.02em]">
            Read the code. Break it if you can.
          </p>
          <a href={REPO} className="shrink-0 rounded-full bg-ink px-8 py-4 text-cream transition-opacity hover:opacity-85">
            Open the repository
          </a>
        </div>
      </div>
    </section>
  );
}

export function Footer() {
  return (
    <footer className="border-t border-rule">
      <div className="mx-auto flex max-w-7xl flex-col gap-4 px-6 py-12 text-sm text-muted md:flex-row md:justify-between md:px-10">
        <p>Built by Roi Castrellon. All data is synthetic; no real patient information.</p>
        <ul className="flex gap-6">
          <li>
            <a className="hover:text-ink" href="https://github.com/DrCiroSmith">GitHub</a>
          </li>
          <li>
            <a className="hover:text-ink" href="https://www.linkedin.com/in/roicast">LinkedIn</a>
          </li>
        </ul>
      </div>
    </footer>
  );
}
