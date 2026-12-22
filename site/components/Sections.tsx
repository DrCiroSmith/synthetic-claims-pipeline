import { asset, REPO } from "./asset";

function Heading({ kicker, title, id }: { kicker: string; title: string; id: string }) {
  return (
    <div className="grid gap-6 md:grid-cols-12">
      <p className="text-xs uppercase tracking-[0.28em] text-muted md:col-span-3">{kicker}</p>
      <h2 id={id} className="font-display text-[clamp(2.5rem,5.5vw,5rem)] font-light leading-[1] tracking-[-0.02em] md:col-span-9">
        {title}
      </h2>
    </div>
  );
}

const features = [
  {
    span: "md:col-span-7 md:row-span-2",
    title: "A real medallion",
    body: "Raw files land in MinIO and load to bronze untouched. Silver types, validates and deduplicates. Gold holds a claim line fact table and per member per month cost by line of business.",
    big: true,
  },
  {
    span: "md:col-span-5",
    title: "Reversals netted by key",
    body: "Each claim line carries its own key for the original, the reversal and the replacement, so net paid never double counts.",
  },
  {
    span: "md:col-span-5",
    title: "NPI check digit, twice",
    body: "Provider IDs pass the Luhn check over the 80840 prefix, written in Python for the generator and as a SQL macro that dbt tests every row with.",
  },
  {
    span: "md:col-span-4",
    title: "Quarantine with a reason",
    body: "Bad claims are held, not dropped: invalid NPI, unknown provider, unknown member or service outside coverage.",
  },
  {
    span: "md:col-span-4",
    title: "Safe to rerun",
    body: "Each batch is logged in bronze. Loading the same batch again is skipped, so nothing is counted twice.",
  },
  {
    span: "md:col-span-4",
    title: "Ready to schedule",
    body: "An Airflow DAG lays out generate, land in MinIO, load bronze, dbt run and dbt test. CI runs the pipeline on every push; the DAG itself has not been run yet.",
  },
];

export function Bento() {
  return (
    <section aria-labelledby="layers" className="border-t border-rule">
      <div className="mx-auto max-w-7xl px-6 py-24 md:px-10">
        <Heading kicker="01, What it does" title="Built like production. Run on synthetic data." id="layers" />
        <ul className="mt-24 grid gap-px border border-rule bg-rule md:auto-rows-[minmax(15rem,auto)] md:grid-cols-12">
          {features.map((f) => (
            <li key={f.title} className={`flex flex-col justify-between bg-paper p-8 md:p-10 ${f.span}`}>
              <h3 className={`font-display tracking-tight ${f.big ? "text-4xl md:text-5xl" : "text-2xl"}`}>{f.title}</h3>
              <p className={`mt-8 leading-relaxed text-muted ${f.big ? "max-w-md text-lg" : ""}`}>{f.body}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

const stats = [
  { value: "45,679", label: "claim lines landed in bronze" },
  { value: "238", label: "duplicate rows removed" },
  { value: "128", label: "claims quarantined, each with a reason" },
  { value: "70", label: "tests passing in CI: 48 dbt and 22 pytest" },
];

export function Proof() {
  return (
    <section aria-labelledby="proof" className="border-t border-rule">
      <div className="mx-auto max-w-7xl px-6 py-24 md:px-10">
        <Heading kicker="02, Proof" title="Every number on this page comes from the pipeline's own run." id="proof" />
        <div className="mt-24 grid gap-12 md:grid-cols-12">
          <div className="md:col-span-7">
            <p className="font-display text-[clamp(3rem,8vw,7.5rem)] font-light leading-none tracking-[-0.03em]">
              $2,985,653.29
            </p>
            <p className="mt-6 max-w-md text-lg text-muted">
              Net paid for one synthetic month, reconciled to the cent across the fact table, silver and the PMPM mart.
              A dbt test fails the build if they ever drift apart.
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-x-8 gap-y-12 md:col-span-5">
            {stats.map((s) => (
              <div key={s.label} className="flex flex-col border-t border-ink pt-4">
                <dt className="order-2 mt-2 text-sm leading-snug text-muted">{s.label}</dt>
                <dd className="order-1 font-display text-4xl tracking-tight">{s.value}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div className="mt-24 grid gap-12 md:grid-cols-12">
          <figure className="md:col-span-7" id="tour">
            <video
              className="w-full bg-ink"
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
          </figure>
          <figure className="md:col-span-5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={asset("/media/pmpm.png")}
              alt="PMPM for December: Medicaid $193.10, Medicare $158.13, Commercial $151.01"
              loading="lazy"
              className="w-full"
            />
            <figcaption className="mt-4 text-sm text-muted">
              Per member per month cost by line of business, from the PMPM mart.
            </figcaption>
          </figure>
        </div>
      </div>
    </section>
  );
}

const tiers = [
  {
    name: "Full stack",
    note: "Docker",
    body: "A compose file for MinIO, PostgreSQL, dbt and Airflow. Not yet run end to end.",
    code: "cp .env.example .env\ndocker compose up -d --build",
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
        <ul className="mt-24 grid gap-6 md:grid-cols-3">
          {tiers.map((t) => (
            <li
              key={t.name}
              className={`flex flex-col border p-8 ${t.featured ? "border-ink bg-ink text-cream" : "border-rule bg-paper"}`}
            >
              <p className={`text-xs uppercase tracking-[0.24em] ${t.featured ? "text-cream/70" : "text-muted"}`}>{t.note}</p>
              <h3 className="mt-6 font-display text-3xl tracking-tight">{t.name}</h3>
              <p className={`mt-4 leading-relaxed ${t.featured ? "text-cream/80" : "text-muted"}`}>{t.body}</p>
              <pre
                tabIndex={0}
                className={`mt-10 overflow-x-auto p-4 font-mono text-xs leading-relaxed ${t.featured ? "bg-cream/10" : "bg-cream"}`}
              >
                <code>{t.code}</code>
              </pre>
            </li>
          ))}
        </ul>
        <div className="mt-24 flex flex-col items-start gap-8 border-t border-rule pt-24 md:flex-row md:items-end md:justify-between">
          <p className="max-w-[18ch] font-display text-[clamp(2.5rem,5vw,4.5rem)] font-light leading-[1] tracking-[-0.02em]">
            Read the code. Break it if you can.
          </p>
          <a href={REPO} className="rounded-full bg-ink px-8 py-4 text-cream transition-opacity hover:opacity-85">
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
