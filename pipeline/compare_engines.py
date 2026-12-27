"""Prove that two databases hold the same results.

    python -m pipeline.compare_engines snapshot --engine postgres --out data/compare/postgres.json
    python -m pipeline.compare_engines snapshot --engine snowflake --out data/compare/snowflake.json
    python -m pipeline.compare_engines diff data/compare/postgres.json data/compare/snowflake.json

A snapshot is a small JSON file, so the evidence outlives the account it came from.
diff prints a Markdown table and exits with an error when any value differs.
"""

import argparse
import json
from decimal import Decimal
from pathlib import Path

# label, query. The last column is the value, the columns before it name the row.
SINGLE = [
    ("Bronze members", "select count(*) from bronze.members"),
    ("Bronze providers", "select count(*) from bronze.providers"),
    ("Bronze claims", "select count(*) from bronze.claims"),
    ("Bronze claim line events", "select count(*) from bronze.claim_lines"),
    ("Tables loaded twice for one batch",
     "select count(*) from (select batch_id, table_name from bronze.load_log "
     "group by batch_id, table_name having count(*) > 1) as twice"),
    ("Silver claim line events", "select count(*) from silver.stg_claim_lines"),
    ("Claims held back", "select count(*) from silver.int_claims_validated where is_quarantined"),
    ("Gold claim lines", "select count(*) from gold.fct_claim_lines"),
    ("Gold billed", "select sum(net_billed_amount) from gold.fct_claim_lines"),
    ("Gold allowed", "select sum(net_allowed_amount) from gold.fct_claim_lines"),
    ("Gold net paid", "select sum(net_paid_amount) from gold.fct_claim_lines"),
    ("Member months", "select count(*) from gold.mart_member_months"),
]
GROUPS = [
    ("Data quality counts", ["row_count"],
     "select check_name, row_count from gold.rpt_data_quality"),
    ("Final line status", ["lines"],
     "select final_line_status, count(*) from gold.fct_claim_lines group by final_line_status"),
    ("Cost per member per month", ["member_months", "claims", "paid_amount", "pmpm"],
     "select month, plan_type, member_months, claims, paid_amount, pmpm from gold.mart_pmpm"),
    ("Provider spend", ["claims", "claim_lines", "paid_amount", "paid_per_claim"],
     "select npi, claims, claim_lines, paid_amount, paid_per_claim from gold.mart_provider_spend"),
]


def number(value):
    """One spelling per number: 12, 12.0 and 12.00 are the same value."""
    d = Decimal(str(value))
    return format(d.quantize(Decimal(1)) if d == d.to_integral_value() else d.normalize(), "f")


def snapshot(query):
    """query(sql) returns a list of rows. Works with any engine that has the schemas."""
    out = {"single": {}, "groups": {}}
    for label, sql in SINGLE:
        out["single"][label] = number(query(sql)[0][0])
    for label, columns, sql in GROUPS:
        values = {}
        for row in query(sql):
            key = " ".join(str(v) for v in row[: len(row) - len(columns)])
            for column, value in zip(columns, row[-len(columns):]):
                values[f"{key} {column}"] = number(value)
        if not values:
            raise SystemExit(f"{label}: no rows. Build the models before taking a snapshot")
        out["groups"][label] = values
    return out


def diff(a, b):
    """Markdown lines and the number of values that differ."""
    lines = ["| Check | First | Second | Different |", "| --- | --- | --- | --- |"]
    total = 0
    for label, _ in SINGLE:
        x, y = a["single"][label], b["single"][label]
        total += x != y
        lines.append(f"| {label} | {x} | {y} | {int(x != y)} |")
    details = []
    for label, _, _ in GROUPS:
        x, y = a["groups"][label], b["groups"][label]
        wrong = [k for k in sorted(x.keys() | y.keys()) if x.get(k) != y.get(k)]
        total += len(wrong)
        lines.append(f"| {label} | {len(x)} values | {len(y)} values | {len(wrong)} |")
        details += [f"{label}: {k}: {x.get(k)} and {y.get(k)}" for k in wrong[:10]]
    return lines + ([""] + details if details else []), total


def postgres_query():
    from pipeline.load_bronze import psql

    return lambda sql: [line.split("|") for line in psql(sql).splitlines()]


def snowflake_query():
    from pipeline.load_snowflake import connect

    cur = connect("CLAIMS_TRANSFORMER").cursor()
    return lambda sql: cur.execute(sql).fetchall()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--engine", choices=["postgres", "snowflake"], required=True)
    s.add_argument("--out", required=True)
    d = sub.add_parser("diff")
    d.add_argument("first")
    d.add_argument("second")
    args = p.parse_args(argv)
    if args.command == "snapshot":
        result = snapshot(postgres_query() if args.engine == "postgres" else snowflake_query())
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"engine": args.engine, **result}, indent=1, sort_keys=True) + "\n")
        print(f"wrote {args.out}")
        return
    first, second = (json.loads(Path(f).read_text()) for f in (args.first, args.second))
    lines, wrong = diff(first, second)
    print(f"First: {first['engine']}. Second: {second['engine']}.\n")
    print("\n".join(lines))
    if wrong:
        raise SystemExit(f"{wrong} values differ")


if __name__ == "__main__":
    main()
