"""Checks for the Snowflake code that need no account. Nothing here runs on Snowflake:
the loader talks to a stand in that keeps tables in memory and honors commit and rollback.

Kept out of tests/ so the test count on the web page stays the PostgreSQL pipeline's own.
"""
import copy
import csv
import re
from pathlib import Path

import pytest

from pipeline.compare_engines import GROUPS, SINGLE, diff, number, snapshot
from pipeline.generate import FILES, generate
from pipeline.load_snowflake import load_batch
from scripts.check_snowflake_sql import postgres_only

ROOT = Path(__file__).resolve().parent.parent
BATCH = "20250102"


class StandIn:
    """Just enough of a Snowflake connection for load_snowflake.py."""

    def __init__(self, lose_rows=0):
        self.tables = {t: [] for t in FILES}
        self.log, self.stage, self.sent, self.saved = [], {}, [], None
        self.lose_rows = lose_rows
        self.result = None

    def execute_string(self, text):
        self.sent.append(text)

    def cursor(self):
        return self

    def close(self):
        pass

    def fetchone(self):
        return self.result

    def execute(self, sql, params=()):
        self.sent.append(sql)
        if m := re.match(r"put 'file://(.+)' (@\S+/) ", sql):
            path = Path(m[1])
            self.stage[f"{m[2]}{path.name}.gz"] = path.read_text()
        elif m := re.match(r"copy into (\w+) \((.+?)\)\nfrom \(select (.+) from (@\S+)\)", sql):
            rows = list(csv.reader(self.stage[m[4]].splitlines()))[1:]
            assert m[2].count(",") == m[3].count(","), "column list and select list differ in length"
            self.tables[m[1]] += [(BATCH, r) for r in rows[: len(rows) - self.lose_rows]]
        elif m := re.match(r"select count\(\*\) from (\w+) where _batch_id", sql):
            self.result = (sum(b == params[0] for b, _ in self.tables[m[1]]),)
        elif sql.startswith("select count(*) from load_log"):
            self.result = (sum(row[:2] == params for row in self.log),)
        elif sql.startswith("insert into load_log"):
            self.log.append(params)
        elif sql == "begin":
            self.saved = copy.deepcopy((self.tables, self.log))
        elif sql == "rollback":
            self.tables, self.log = self.saved
        elif sql != "commit":
            raise AssertionError(f"unexpected statement: {sql}")


@pytest.fixture
def batch(tmp_path):
    return generate(tmp_path / "with space", BATCH, seed=5, n_members=100, n_providers=20, n_claims=300)


def test_every_row_is_loaded_and_logged_once(batch):
    folder, counts = batch
    db = StandIn()
    assert load_batch(db, folder, BATCH) == counts
    assert {t: len(rows) for t, rows in db.tables.items()} == counts
    assert {(row[1], row[3]) for row in db.log} == set(counts.items())
    again = load_batch(db, folder, BATCH)
    assert all(v.startswith("skipped") for v in again.values())
    assert {t: len(rows) for t, rows in db.tables.items()} == counts


def test_a_short_load_is_rolled_back_and_not_logged(batch):
    db = StandIn(lose_rows=1)
    with pytest.raises(RuntimeError, match="members"):
        load_batch(db, batch[0], BATCH)
    assert db.log == [] and db.tables["members"] == []
    assert db.sent[-1] == "rollback"


@pytest.mark.parametrize("change", [
    lambda t: t.replace("plan_type", "plan", 1),              # wrong header
    lambda t: t.rstrip("\n").rsplit(",", 1)[0] + "\n",        # last row is one field short
    lambda t: t.rstrip("\n") + ",extra\n",                    # last row has one field too many
])
def test_a_bad_file_is_refused_before_upload(batch, change):
    path = batch[0] / "members.csv"
    path.write_text(change(path.read_text()))
    db = StandIn()
    with pytest.raises(ValueError):
        load_batch(db, batch[0], BATCH)
    assert not any(s.startswith("put") for s in db.sent)


def test_unsafe_batch_id_sends_nothing(tmp_path):
    db = StandIn()
    with pytest.raises(ValueError):
        load_batch(db, tmp_path, "x'; drop schema bronze; --")
    assert db.sent == []


@pytest.mark.parametrize("path", ["sql/bronze.sql", "sql/snowflake/bronze.sql"])
def test_both_bronze_schemas_hold_the_extract_columns(path):
    text = (ROOT / path).read_text()
    for table, cols in FILES.items():
        body = re.search(rf"create table if not exists (?:bronze\.)?{table} \((.+?)\n\);", text, re.S)[1]
        assert re.findall(r"(\w+) (?:text|varchar)(?=,)", body) == cols


def test_setup_can_run_twice_and_the_reader_cannot_write():
    text = re.sub(r"/\*.*?\*/", "", (ROOT / "sql/snowflake/setup.sql").read_text(), flags=re.S)
    statements = [" ".join(s.split()) for s in text.split(";") if s.strip()]
    assert all("if not exists" in s for s in statements if s.startswith("create"))
    reader = [s for s in statements if s.endswith("to role claims_reader")]
    assert reader and all(re.match(r"grant (usage|select) on ", s) for s in reader)
    assert not any("bronze" in s or "silver" in s for s in reader)


@pytest.mark.parametrize("sql", [
    "select a ~ '^x$'", "select * from generate_series(1, 3)", "select bool_or(a)",
    "select (array_agg(a order by b desc))[1]", "select now()", "select distinct on (a) a",
    "select count(*) filter (where a)",
])
def test_postgres_only_sql_is_caught(sql):
    assert postgres_only(sql)


def test_no_model_uses_postgres_only_sql():
    files = [f for d in ("models", "macros", "tests") for f in (ROOT / "dbt/claims" / d).rglob("*.sql")]
    assert len(files) > 20
    assert {f.name: postgres_only(re.sub(r"{#.*?#}", "", f.read_text(), flags=re.S)) for f in files} \
        == {f.name: [] for f in files}


def fake_results(pmpm="7.50"):
    def query(sql):
        for _, columns, group_sql in GROUPS:
            if sql == group_sql:
                return [["2025-01-01", "MEDICARE", 2, 3, "15.00", pmpm]] if "mart_pmpm" in sql \
                    else [["key", *([1] * len(columns))]]
        return [[12]]
    return query


def test_numbers_match_whatever_way_an_engine_writes_them():
    assert number("12.00") == number(12) == number(12.0) == "12"
    assert number("0.50") == "0.5" and number("-3.10") == "-3.1" and number("1000") == "1000"
    assert diff(snapshot(fake_results("7.50")), snapshot(fake_results("7.5000")))[1] == 0


def test_one_cent_of_difference_is_reported():
    lines, wrong = diff(snapshot(fake_results("7.50")), snapshot(fake_results("7.51")))
    assert wrong == 1
    assert any("MEDICARE pmpm: 7.5 and 7.51" in line for line in lines)


def test_a_missing_row_is_a_difference():
    a, b = snapshot(fake_results()), snapshot(fake_results())
    b["groups"]["Provider spend"].popitem()
    assert diff(a, b)[1] == 1
    assert len(a["single"]) == len(SINGLE)


def test_empty_results_are_not_a_match():
    with pytest.raises(SystemExit, match="no rows"):
        snapshot(lambda sql: [[0]] if sql in dict(SINGLE).values() else [])
