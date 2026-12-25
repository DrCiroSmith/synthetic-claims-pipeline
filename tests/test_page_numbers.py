"""The six rows on the web page's first screen must exist in the generated file and add up."""
import csv
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

from pipeline.generate import generate

SAMPLE = json.loads((Path(__file__).parent.parent / "site" / "figures" / "page.json").read_text())["sample"]


@pytest.fixture(scope="module")
def lines(tmp_path_factory):
    target, _ = generate(tmp_path_factory.mktemp("page"), "20251231")
    with open(target / "claim_lines.csv", newline="") as fh:
        return list(csv.DictReader(fh))


def test_six_rows_are_in_the_file(lines):
    in_file = Counter((r["claim_id"], r["adjudicated_date"], r["paid_amount"]) for r in lines if r["line_number"] == "1")
    on_page = Counter((r["claim"], r["date"], r["paid"]) for r in SAMPLE["rows"])
    assert len(SAMPLE["rows"]) == 6
    # Equal counts, not just presence: the repeated row is on the page as often as in the file.
    assert {k: in_file[k] for k in on_page} == dict(on_page)


def test_six_rows_add_up_to_the_two_totals():
    paid = [Decimal(r["paid"]) for r in SAMPLE["rows"]]
    assert sum(paid) == Decimal(SAMPLE["arrived"]) == Decimal("377.34")
    kept = [Decimal(r["paid"]) for r in SAMPLE["rows"] if not r["wrong"]]
    assert sum(kept) == Decimal(SAMPLE["correct"]) == Decimal("165.29")


def test_crossed_out_rows_are_wrong_for_the_reason_shown(lines):
    wrong = [r for r in SAMPLE["rows"] if r["wrong"]]
    assert [r["note"] for r in wrong] == ["same row sent twice", "held: outside coverage"]
    twice = [r for r in lines if (r["claim_id"], r["adjudicated_date"], r["paid_amount"])
             == (wrong[0]["claim"], wrong[0]["date"], wrong[0]["paid"])]
    assert len(twice) == 2 and twice[0] == twice[1]
