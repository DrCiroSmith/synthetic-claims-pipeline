"""Read every number shown on the web page from the pipeline's own tables.

    python scripts/page_numbers.py --write   # refresh site/figures/*.json after a run
    python scripts/page_numbers.py --check   # fail if the page and the tables differ

Run it after the default batch (seed 42, batch 20251231) is loaded and built. CI runs
--check on every push, so the page cannot show a number the pipeline did not produce.
"""

import argparse
import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.load_bronze import psql  # noqa: E402
from scripts.demo_rows import demo  # noqa: E402

DATA = ROOT / "site" / "figures"
RUN_RESULTS = ROOT / "dbt" / "claims" / "target" / "run_results.json"

# The six rows on the first screen, in reading order: claim line key and the note beside it.
# The key C0009153-1-0 is in the file twice, so it is listed twice.
SIX_ROWS = [
    ("C0009100-1-0", "clean", False),
    ("C0009153-1-0", "first payment", False),
    ("C0009153-1-0", "same row sent twice", True),
    ("C0009153-1-1", "payment taken back", False),
    ("C0009153-1-2", "corrected payment", False),
    ("C0000351-1-0", "held: outside coverage", True),
]
PLANS = ["Medicare", "Medicaid", "Commercial"]


def rows(sql):
    out = psql(sql)
    return [line.split("|") for line in out.splitlines()] if out else []


def one(sql):
    return rows(sql)[0][0]


def six_rows():
    keys = sorted({k for k, _, _ in SIX_ROWS})
    in_list = ", ".join(f"'{k}'" for k in keys)
    found = {}
    for key, claim, paid, day in rows(
        "select claim_line_key, claim_id, paid_amount, adjudicated_date "
        f"from bronze.claim_lines where claim_line_key in ({in_list})"
    ):
        found.setdefault(key, []).append((claim, paid, day))
    wanted = [k for k, _, _ in SIX_ROWS]
    for key in keys:
        if len(found.get(key, [])) != wanted.count(key):
            raise SystemExit(f"{key}: expected {wanted.count(key)} row(s) in bronze, found {len(found.get(key, []))}")
    out = []
    for key, note, wrong in SIX_ROWS:
        claim, paid, day = found[key][0]
        out.append({"claim": claim, "date": day, "paid": paid, "note": note, "wrong": wrong})
    lines = ", ".join(sorted({f"'{k.rsplit('-', 1)[0]}'" for k in keys}))
    correct = one(f"select sum(net_paid_amount) from gold.fct_claim_lines where claim_line_id in ({lines})")
    arrived = one(f"select sum(paid_amount::numeric) from bronze.claim_lines where claim_line_key in ({in_list})")
    return {"rows": out, "arrived": arrived, "correct": correct}


def page():
    held = dict(rows("select quarantine_reason, count(*) from silver.int_claims_validated where is_quarantined group by 1"))
    kept = dict(rows(
        "select l.adjustment_seq, count(*) from silver.stg_claim_lines l "
        "join silver.int_claims_validated c using (claim_id) where not c.is_quarantined group by 1"))
    return {
        "source": "synthetic data, seed 42, batch 20251231",
        "sample": six_rows(),
        "claimLine": {
            "arrived": one("select sum(paid_amount::numeric) from bronze.claim_lines where claim_id = 'C0009153' and line_number = '1'"),
            "correct": one("select net_paid_amount from gold.fct_claim_lines where claim_line_id = 'C0009153-1'"),
        },
        "records": int(one("select count(*) from bronze.claim_lines")),
        "cleanLines": int(one("select count(*) from gold.fct_claim_lines")),
        "claims": int(one("select count(*) from silver.int_claims_validated")),
        "held": sum(int(v) for v in held.values()),
        "heldReasons": {
            "badNpi": int(held.get("INVALID_NPI", 0)),
            "unknownMember": int(held.get("UNKNOWN_MEMBER", 0)),
            "outsideCoverage": int(held.get("OUTSIDE_COVERAGE", 0)),
        },
        "difference": {
            "duplicates": int(one("select row_count from gold.rpt_data_quality where check_name = 'duplicate_claim_line_rows'")),
            "onHeldClaims": int(one(
                "select count(*) from silver.stg_claim_lines join silver.int_claims_validated using (claim_id) where is_quarantined")),
            "takenBack": int(kept["1"]),
            "corrected": int(kept["2"]),
        },
        "netPaid": {
            "silver": one("select sum(n.net_paid_amount) from silver.int_claim_lines_netted n "
                          "join silver.int_claims_validated c using (claim_id) where not c.is_quarantined"),
            "facts": one("select sum(net_paid_amount) from gold.fct_claim_lines"),
            "pmpm": one("select sum(paid_amount) from gold.mart_pmpm"),
        },
        "checks": {"dbt": dbt_tests(), "python": python_tests()},
    }


def pmpm():
    data = {}
    for month, plan, value in rows("select to_char(month, 'YYYY-MM'), plan_type, pmpm from gold.mart_pmpm order by 1"):
        data.setdefault(plan.capitalize(), []).append((month, float(value)))
    return {
        "source": "gold.mart_pmpm, synthetic data (seed 42, batch 20251231)",
        "series": [{"plan": p, "months": [m for m, _ in data[p]], "values": [v for _, v in data[p]]} for p in PLANS],
    }


def dbt_tests():
    """Number of dbt tests in the last build, or the published count when dbt has not run here."""
    if RUN_RESULTS.exists():
        results = json.loads(RUN_RESULTS.read_text())["results"]
        tests = [r for r in results if r["unique_id"].startswith("test.")]
        if any(r["status"] != "pass" for r in tests):
            raise SystemExit("the last dbt build has a test that did not pass")
        return len(tests)
    return json.loads((DATA / "page.json").read_text())["checks"]["dbt"]


def python_tests():
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
                         cwd=ROOT, check=True, capture_output=True, text=True).stdout
    return int(re.search(r"(\d+) tests? collected", out).group(1))


def consistent(p):
    """Relations the page's wording depends on, whatever the numbers are."""
    s, d = p["sample"], p["difference"]
    assert sum(Decimal(r["paid"]) for r in s["rows"]) == Decimal(s["arrived"])
    assert sum(Decimal(r["paid"]) for r in s["rows"] if not r["wrong"]) == Decimal(s["correct"])
    assert len(set(p["netPaid"].values())) == 1, p["netPaid"]
    assert p["records"] - p["cleanLines"] == sum(d.values()), d
    assert p["held"] == sum(p["heldReasons"].values()), p["heldReasons"]


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    args = a.parse_args(argv)
    p = page()
    consistent(p)
    for name, fresh in (("page.json", p), ("pmpm.json", pmpm()), ("demo.json", demo())):
        path = DATA / name
        if args.write:
            path.write_text(json.dumps(fresh, indent=1) + "\n")
        elif json.loads(path.read_text()) != fresh:
            shown = json.loads(path.read_text())
            diff = [k for k in fresh if fresh[k] != shown.get(k)]
            raise SystemExit(f"{path.relative_to(ROOT)} does not match the tables: {diff}")
    print("page numbers written" if args.write else "every page number matches the tables")


if __name__ == "__main__":
    main()
