import page, { day, money } from "./figures";
import Pen from "./Pen";

/** The printed claims report: six real rows from the generated file and the two totals they give. */
export default function Report() {
  const { rows, arrived, correct } = page.sample;
  return (
    <figure className="sheet">
      <div className="sheet-paper">
        <table className="ledger">
          <caption>Six rows from the claims file</caption>
          <thead className="sr-only">
            <tr>
              <th scope="col">Claim</th>
              <th scope="col">Date</th>
              <th scope="col">Amount in dollars</th>
              <th scope="col">What it is</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => {
              const repeats = i > 0 && rows[i - 1].claim === r.claim;
              const group = rows.filter((o) => o.claim === r.claim).length > 1;
              const edge = !group ? "" : !repeats ? "group group-first" : rows[i + 1]?.claim === r.claim ? "group" : "group group-last";
              return (
                <tr key={i} className={`${r.wrong ? "wrong" : ""} ${edge}`}>
                  <td className="claim">{repeats ? <span className="sr-only">{r.claim}</span> : r.claim}</td>
                  <td className="date">{day(r.date)}</td>
                  <td className="amount">
                    {r.wrong ? (
                      <del>
                        {r.paid}
                        <Pen kind="strike" />
                      </del>
                    ) : (
                      r.paid
                    )}
                  </td>
                  <td className="note">{r.note}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <dl className="totals">
          <div className="before">
            <dt>Added up as it arrived</dt>
            <dd>{money(arrived)}</dd>
          </div>
          <div className="after">
            <dt>
              Correct total <span>for this six&nbsp;row&nbsp;example</span>
            </dt>
            <dd>
              {money(correct)}
              <Pen kind="underline" />
            </dd>
          </div>
        </dl>
      </div>
    </figure>
  );
}
