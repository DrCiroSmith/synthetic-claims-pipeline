import PmpmChart from "./PmpmChart";

export default function Costs() {
  return (
    <section id="costs" className="costs" aria-labelledby="costs-title">
      <div className="costs-head">
        <h2 id="costs-title">What the clean data answers: cost per member per month.</h2>
        <p>
          Paid amount per enrolled member in 2025, by plan. Each panel shows one plan in dark ink and the other two behind
          it. Claim volume follows federal 2023 spending per enrollee. Synthetic data.
        </p>
      </div>
      <PmpmChart />
    </section>
  );
}
