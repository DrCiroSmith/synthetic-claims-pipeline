import page, { count } from "./figures";
import { asset, REPO } from "./asset";

const LAYERS = [
  { key: "bronze", name: "Bronze", tables: "claim_lines, claims, members, providers", note: "Raw text, exactly as it arrived, plus batch and load time." },
  { key: "silver", name: "Silver", tables: "stg_claim_lines, int_claims_validated, int_claim_lines_netted", note: "Typed and checked, with one row kept for each key, then settled to one row per claim line." },
  { key: "gold", name: "Gold", tables: "fct_claim_lines, mart_pmpm, rpt_data_quality", note: "Facts and marts. A test fails the build if their totals drift apart." },
];

const NETTING = `select
    claim_id, line_number,
    sum(paid_amount)
      as net_paid_amount
from stg_claim_lines
group by claim_id, line_number`;

const RUN = `pip install -r requirements.txt
python -m pipeline.generate \\
  --out data/landing \\
  --batch-id 20251231
python -m pipeline.load_bronze \\
  --src data/landing \\
  --batch-id 20251231
cd dbt/claims
dbt build --profiles-dir .`;

export default function Engineers() {
  const { difference: d, heldReasons: h, checks } = page;
  const file = (path: string) => `${REPO}/blob/main/${path}`;
  return (
    <section id="engineers" className="engineers" aria-labelledby="eng-title">
      <h2 id="eng-title">For engineers</h2>

      <ol className="layers" aria-label="The three data layers">
        {LAYERS.map((l) => (
          <li key={l.key}>
            <img src={asset(`/media/coin-${l.key}.webp`)} alt="" width={520} height={520} loading="lazy" />
            <h3>{l.name}</h3>
            <p>{l.note}</p>
            <p className="tables">{l.tables}</p>
          </li>
        ))}
      </ol>

      <div className="eng-grid">
        <div>
          <h3>
            Why {count(page.records)} records become {count(page.cleanLines)} lines
          </h3>
          <p>The difference is not a count of errors. Most of it is payments that were taken back or corrected and now sit inside their own line.</p>
          <table className="facts">
            <tbody>
              <tr>
                <th scope="row">Payments taken back</th>
                <td>{count(d.takenBack)}</td>
              </tr>
              <tr>
                <th scope="row">Corrected payments</th>
                <td>{count(d.corrected)}</td>
              </tr>
              <tr>
                <th scope="row">Rows on held claims</th>
                <td>{count(d.onHeldClaims)}</td>
              </tr>
              <tr>
                <th scope="row">Repeated rows</th>
                <td>{count(d.duplicates)}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div>
          <h3>Why {count(page.held)} claims are held</h3>
          <p>Nothing is deleted. Each held claim keeps its reason in the checked claims table.</p>
          <table className="facts">
            <tbody>
              <tr>
                <th scope="row">Provider number fails its check digit</th>
                <td>{h.badNpi}</td>
              </tr>
              <tr>
                <th scope="row">Member not found</th>
                <td>{h.unknownMember}</td>
              </tr>
              <tr>
                <th scope="row">Service outside coverage dates</th>
                <td>{h.outsideCoverage}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div>
          <h3>How a payment is settled</h3>
          <p>
            Every original, reversal and replacement has its own key, so summing a line gives its final amount. Shortened
            from <a href={file("dbt/claims/models/intermediate/int_claim_lines_netted.sql")}>the full model</a>.
          </p>
          <pre tabIndex={0} aria-label="SQL that settles each claim line">
            <code>{NETTING}</code>
          </pre>
        </div>
        <div>
          <h3>{checks.dbt + checks.python} automated checks on every push</h3>
          <p>
            {checks.dbt} dbt tests and {checks.python} Python tests. They cover keys, provider check digits, reversals that
            mirror their original, coverage dates, repeat loads, and matching totals between layers.
          </p>
          <p>
            A separate step compares <a href={file("scripts/page_numbers.py")}>every pipeline number on this page</a> with
            the tables and fails if one differs.
          </p>
          <p>
            <a href={file("airflow/dags/claims_pipeline.py")}>An Airflow schedule</a> runs the same steps in Docker with
            MinIO storage. It is tested there, not used in production.
          </p>
        </div>
        <div>
          <h3>What has not been done</h3>
          <ul className="plain">
            <li>No real claims have gone through it. The file is generated, with errors planted on purpose.</li>
            <li>Two different rows that arrive with the same key have not been tested. Only one would be kept.</li>
            <li>It has not been tested at the volume of a real health plan.</li>
          </ul>
        </div>
        <div>
          <h3>Run it yourself</h3>
          <p>
            You need Python 3.12, PostgreSQL and its <code>psql</code> client. Connection settings are in{" "}
            <a href={`${REPO}#run-it-without-docker`}>the README</a>.
          </p>
          <pre tabIndex={0} aria-label="Commands to run the pipeline">
            <code>{RUN}</code>
          </pre>
        </div>
      </div>

      <a className="button" href={REPO}>
        Open the repository
      </a>
    </section>
  );
}
