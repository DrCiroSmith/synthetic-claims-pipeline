"use client";

import { useState } from "react";
import demo from "../figures/demo.json";
import page, { count, money } from "./figures";

type Row = Record<string, string | number | boolean | null>;
type Column = [string, string];
type Stage = "raw" | "bronze" | "silver" | "gold";
type Source = keyof typeof demo.raw;
const stages: [Stage, string, string][] = [
  ["raw", "01 · Raw files", "4 CSV extracts"],
  ["bronze", "02 · Bronze", "Preserve source"],
  ["silver", "03 · Silver", "Validate and reconcile"],
  ["gold", "04 · Gold", "Analytics-ready"],
];
const sourceColumns: Record<Source, Column[]> = {
  claim_lines: [["claim_line_key", "Event key"], ["procedure_code", "Code"], ["paid_amount", "Paid ($)"], ["line_status", "Status"]],
  claims: [["claim_id", "Claim ID"], ["member_id", "Member ID"], ["provider_npi", "Provider NPI"], ["service_from_date", "Service date"]],
  members: [["member_id", "Member ID"], ["plan_type", "Plan"], ["coverage_start", "Coverage start"], ["coverage_end", "Coverage end"]],
  providers: [["npi", "Provider NPI"], ["specialty", "Specialty"], ["state", "State"]],
};
const bronzeColumns: Column[] = [["claim_line_key", "Event key"], ["paid_amount", "Paid ($)"], ["_batch_id", "Batch"], ["_source_file", "Source file"]];
const validationColumns: Column[] = [["claim_id", "Claim ID"], ["member_found", "Member found"], ["npi_is_valid", "NPI valid"], ["within_coverage", "Covered"], ["quarantine_reason", "Hold reason"]];
const factColumns: Column[] = [["claim_line_id", "Line ID"], ["plan_type", "Plan"], ["procedure_code", "Code"], ["net_paid_amount", "Net paid ($)"], ["final_line_status", "Final status"]];
const martColumns: Column[] = [["plan_type", "Plan"], ["member_months", "Member months"], ["paid_amount", "Net paid ($)"], ["pmpm", "PMPM ($)"]];
function issues(rows: Row[], key: string, row: Row) {
  const check = demo.silver.validation.find(c => c.claim_id === (row.claim_id ?? String(row.claim_line_key ?? "").split("-")[0]));
  const value = row[key];
  return (key === "procedure_code" && typeof value === "string" && value !== value.trim().toUpperCase()) ||
    (key === "claim_line_key" && (rows.filter(r => r[key] === value).length > 1 || check?.quarantine_reason != null)) ||
    (key === "quarantine_reason" && value != null) ||
    (key === "member_id" && check?.member_found === false) ||
    (key === "provider_npi" && check?.npi_is_valid === false) ||
    (key === "service_from_date" && check?.member_found && check.within_coverage === false) ||
    value === false || value === "REVERSAL";
}
function display(value: Row[string], key: string) {
  if (value == null || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (key === "procedure_code" && typeof value === "string" && value !== value.trim()) return `“${value.replace(/ /g, "·")}”`;
  if (["paid_amount", "net_paid_amount", "pmpm"].includes(key)) return Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (key === "member_months") return count(Number(value));
  return String(value).replaceAll("_", key === "quarantine_reason" ? " " : "_");
}
function Dataset({ title, columns, rows, description }: { title: string; columns: Column[]; rows: Row[]; description: string }) {
  return <div className="journey-dataset">
    <h3>{title}</h3><p className="journey-caption">{description}</p>
    <table className="journey-table"><caption className="sr-only">{title}: selected columns and rows</caption>
      <thead><tr>{columns.map(([key, label]) => <th key={key} scope="col">{label}</th>)}</tr></thead>
      <tbody>{rows.map((row, i) => <tr key={i}>{columns.map(([key, label]) => <td key={key} data-label={label} className={issues(rows, key, row) ? "journey-flag" : undefined}>{display(row[key], key)}</td>)}</tr>)}</tbody>
    </table>
  </div>;
}
export default function DataJourney() {
  const [stage, setStage] = useState<Stage>("raw");
  const [source, setSource] = useState<Source>("claim_lines");
  const [silver, setSilver] = useState<"events" | "validation">("validation");
  const [gold, setGold] = useState<"facts" | "mart">("facts");
  const explanation: Record<Stage, string> = {
    raw: "Four source files hold different pieces of the same event. An identifier may be missing, a code may have whitespace, and a payment can arrive more than once.",
    bronze: "The loader preserves source values, including mistakes, and adds file and batch lineage. The original records remain available for audit.",
    silver: "dbt standardizes types and codes, removes duplicate event keys, joins claims to members and providers, and holds claims that fail validation. Reversals remain legitimate signed events.",
    gold: "The fact table settles each accepted claim line to its final state, combines its member plan and procedure, and feeds reporting marts. Held claims do not enter the facts.",
  };
  return <section id="data-journey" className="data-journey" aria-labelledby="journey-title">
    <header className="journey-head"><p className="journey-kicker">Explore the actual synthetic data</p>
      <h2 id="journey-title">Four messy files. One trustworthy reporting layer.</h2>
      <p>Follow selected records from the generated CSV extracts through the actual PostgreSQL and dbt tables. The right-hand Gold view is the output, not a mockup.</p></header>
    <div className="journey-stats">
      <div><strong>{Object.keys(demo.counts).length} source files</strong><p>Members, providers, claims and claim events</p></div>
      <div><strong>{count(page.records)} → {count(page.cleanLines)}</strong><p>Raw events to validated claim lines</p></div>
      <div><strong>{money(page.netPaid.facts)}</strong><p>Full-batch financial total, reconciled</p></div>
    </div>
    <div className="journey-stages" aria-label="Choose a pipeline stage">
      {stages.map(([id, title, subtitle]) => <button key={id} type="button" aria-pressed={stage === id} onClick={() => setStage(id)}><strong>{title}</strong><span>{subtitle}</span></button>)}
    </div>
    <p className="journey-explain" aria-live="polite">{explanation[stage]}</p>
    <div className="journey-compare">
      <div className="journey-panel journey-input">
        <p className="journey-label">{stage === "gold" ? "Reporting output" : "Inspect source and transformation"}</p>
        {stage === "raw" && <><div className="journey-choices journey-file-choices" aria-label="Choose a source file">{(Object.keys(demo.raw) as Source[]).map(id => <button key={id} type="button" aria-pressed={source === id} onClick={() => setSource(id)}>{id}.csv <span>{count(demo.counts[id])} rows</span></button>)}</div>
          <Dataset title={source + ".csv"} columns={sourceColumns[source]} rows={demo.raw[source]} description="Selected source records; dots (·) reveal spaces in dirty codes. Red highlights records to investigate, such as duplicate keys, reversals and validation failures. A reversal is not itself an error." />
        </>}
        {stage === "bronze" && <Dataset title="bronze.claim_lines" columns={bronzeColumns} rows={demo.bronze} description="Original events, including duplicates, with deterministic batch ID and source filename. Load timestamp is also stored, but omitted here." />}
        {stage === "silver" && <><div className="journey-choices" aria-label="Choose a Silver table"><button type="button" aria-pressed={silver === "validation"} onClick={() => setSilver("validation")}>Claim validation</button><button type="button" aria-pressed={silver === "events"} onClick={() => setSilver("events")}>Typed events</button></div>
          {silver === "validation" ? <Dataset title="silver.int_claims_validated" columns={validationColumns} rows={demo.silver.validation} description="Checks refer to member and provider source tables. A hold reason keeps the claim available for review but out of Gold." /> : <Dataset title="silver.stg_claim_lines" columns={sourceColumns.claim_lines} rows={demo.silver.events} description="One row per event key. Uppercased, trimmed procedure codes and numeric amounts; signed reversals retained." />}
        </>}
        {stage === "gold" && <Dataset title="gold.mart_pmpm" columns={martColumns} rows={demo.gold.mart} description="January 2025, whole synthetic batch, not just the featured claims. Paid per covered member per month, grouped by plan." />}
      </div>
      <div className="journey-panel journey-output">
        <p className="journey-label">Validated Gold output</p>
        <div className="journey-choices" aria-label="Choose Gold output"><button type="button" aria-pressed={gold === "facts"} onClick={() => setGold("facts")}>Claim-line facts</button><button type="button" aria-pressed={gold === "mart"} onClick={() => setGold("mart")}>Monthly report</button></div>
        {gold === "facts" ? <Dataset title="gold.fct_claim_lines" columns={factColumns} rows={demo.gold.facts} description="Same selected line IDs, after validation and netting; duplicate and reversal events no longer create extra fact rows." /> : <Dataset title="gold.mart_pmpm" columns={martColumns} rows={demo.gold.mart} description="January 2025, whole synthetic batch. The cost metric is net paid divided by covered member-months." />}
        <div className="journey-proof"><strong>What changed?</strong><p>{demo.raw.claim_lines.length} selected raw events → {demo.silver.events.length} unique typed events → {demo.gold.facts.length} accepted Gold facts.</p><p>{count(page.held)} claims in the full batch are held for review, rather than silently deleted.</p></div>
      </div>
    </div>
    <p className="journey-provenance">All records are synthetic. Selected columns only; no patient information. Batch 20251231, seed 42. The source samples and destination rows are independently queried from the pipeline tables and checked by CI.</p>
  </section>;
}
