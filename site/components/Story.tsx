import page, { money } from "./figures";

export default function Story() {
  return (
    <section id="story" className="story" aria-labelledby="story-title">
      <h2 id="story-title">A claims file is a list of events, not a list of final payments.</h2>
      <div className="story-grid">
        <div>
          <h3>The problem</h3>
          <p>
            A claim asks an insurer to pay for someone&apos;s care. The same row can arrive twice. A payment can be taken back
            and corrected later. Some claims name a member who had no coverage that day. Add the column up as it arrives and
            the total is wrong.
          </p>
        </div>
        <div>
          <h3>What I built</h3>
          <p>
            Python creates and loads the file. PostgreSQL keeps an untouched copy, and dbt cleans it in steps: it drops
            repeated rows, settles each payment to its final amount, and holds suspect claims with a written reason
            instead of deleting them.
          </p>
        </div>
        <div>
          <h3>What worked</h3>
          <p>
            The final total, {money(page.netPaid.facts)}, is the same in the cleaned records, the claim line table and the
            monthly cost table. Loading the same file twice changes nothing. That match is between my own tables. No
            outside source confirms it.
          </p>
        </div>
        <div>
          <h3>What went wrong</h3>
          <p>
            An early review found mistakes in my coverage checks and my duplicate count, so I fixed them and added tests.
            Later I saw that my synthetic Medicaid members cost more than Medicare members. The federal 2023 figures I use
            as a guide have them the other way round, so I changed my assumptions and published every number again.
          </p>
        </div>
      </div>
    </section>
  );
}
