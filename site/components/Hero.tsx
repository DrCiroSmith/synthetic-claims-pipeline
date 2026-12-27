import page, { count, money } from "./figures";
import { REPO } from "./asset";
import Report from "./Report";

export default function Hero() {
  return (
    <section id="top" className="hero">
      <nav aria-label="Main" className="nav">
        <a href="#story">How it works</a>
        <a href="#engineers">For engineers</a>
        <a href={REPO}>GitHub</a>
      </nav>
      <div className="hero-text">
        <h1>I built a pipeline that catches payment errors in healthcare claims and gets the total right.</h1>
        <p className="scale">
          <span>{money(page.netPaid.facts)} in simulated payments,</span> <span>matching in all three reporting steps.</span>
        </p>
        <p className="synthetic">Synthetic data demonstration</p>
        <p className="tools">
          <span>Python, PostgreSQL and dbt, with</span>{" "}
          <span>{page.checks.dbt + page.checks.python} automated checks on every push.</span>
        </p>
      </div>
      <Report />
      <dl className="results">
        <div>
          <dt>{count(page.records)} claim records</dt>
          <dd>became {count(page.cleanLines)} clean claim lines</dd>
        </div>
        <div>
          <dt>
            {count(page.held)} of {count(page.claims)} claims
          </dt>
          <dd>held for review, each with a reason</dd>
        </div>
        <div className="results-total">
          <dt>{money(page.netPaid.facts)}</dt>
          <dd>in simulated payments, the same in all three reporting steps</dd>
        </div>
      </dl>
    </section>
  );
}
