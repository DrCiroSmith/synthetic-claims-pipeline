"""Read compiled dbt SQL as Snowflake SQL, without an account.

    cd dbt/claims && dbt compile --target snowflake --no-introspect --no-populate-cache --profiles-dir .
    python scripts/check_snowflake_sql.py dbt/claims/target/compiled sql/snowflake/bronze.sql

Every file must parse in the Snowflake dialect of sqlglot, and none may use a construct
that only PostgreSQL has. This finds syntax problems early. It is not a run on Snowflake.
"""

import re
import sys
from pathlib import Path

POSTGRES_ONLY = {
    "the ~ operator": r"~",
    "generate_series": r"\bgenerate_series\s*\(",
    "bool_or or bool_and": r"\bbool_(or|and)\s*\(",
    "order by inside array_agg": r"\barray_agg\s*\([^)]*\border\s+by\b",
    "now()": r"\bnow\s*\(",
    "distinct on": r"\bdistinct\s+on\b",
    "filter (where ...)": r"\bfilter\s*\(\s*where\b",
}


def postgres_only(sql):
    """Names of PostgreSQL only constructs in the code, ignoring comments and text values."""
    code = re.sub(r"/\*.*?\*/|--[^\n]*|'(?:[^']|'')*'", " ", sql, flags=re.S)
    return [name for name, pattern in POSTGRES_ONLY.items() if re.search(pattern, code, re.I)]


def main(paths):
    import sqlglot

    files = [f for p in map(Path, paths) for f in ([p] if p.is_file() else sorted(p.rglob("*.sql")))]
    if not files:
        raise SystemExit("no SQL files found: run dbt compile first")
    problems = []
    for f in files:
        sql = f.read_text()
        problems += [f"{f}: uses {name}" for name in postgres_only(sql)]
        try:
            sqlglot.parse(sql, read="snowflake")
        except sqlglot.errors.ParseError as e:
            problems.append(f"{f}: does not parse: {str(e).splitlines()[0]}")
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"{len(files)} files read as Snowflake SQL, no problems found (not a run on Snowflake)")


if __name__ == "__main__":
    main(sys.argv[1:])
