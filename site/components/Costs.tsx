import PmpmChart from "./PmpmChart";

export default function Costs() {
  return (
    <section id="costs" className="costs" aria-labelledby="costs-title">
      <div className="costs-head">
        <h2 id="costs-title">What the clean data answers: cost per member per month.</h2>
        <p>
          Simulated amount paid per covered member in 2025, by plan. I set how often each plan has claims using federal 2023
          spending per person as a guide, so this shows the method, not real costs. Each panel shows one plan in dark ink
          and the other two behind it.
        </p>
      </div>
      <PmpmChart />
    </section>
  );
}
