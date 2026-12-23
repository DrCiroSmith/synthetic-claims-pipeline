import csv
import hashlib
from collections import Counter
from decimal import Decimal

import pytest

from pipeline.generate import FILES, generate
from pipeline.npi import is_valid_npi

SMALL = dict(seed=11, n_members=300, n_providers=60, n_claims=3000)


def read(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def batch(tmp_path_factory):
    out = tmp_path_factory.mktemp("landing")
    target, counts = generate(out, "20250101", **SMALL)
    return target, counts


def test_same_seed_same_files(tmp_path, batch):
    target, _ = batch
    again, _ = generate(tmp_path, "20250101", **SMALL)
    for name in FILES:
        a = hashlib.sha256((target / f"{name}.csv").read_bytes()).hexdigest()
        b = hashlib.sha256((again / f"{name}.csv").read_bytes()).hexdigest()
        assert a == b, name


def test_headers_match_contract(batch):
    target, _ = batch
    for name, cols in FILES.items():
        with open(target / f"{name}.csv") as fh:
            assert fh.readline().strip().split(",") == cols


def test_provider_npis_valid_and_unique(batch):
    rows = read(batch[0] / "providers.csv")
    npis = [r["npi"] for r in rows]
    assert len(set(npis)) == len(npis)
    assert all(is_valid_npi(n) for n in npis)


def test_reversals_have_own_key_and_mirror_original(batch):
    lines = read(batch[0] / "claim_lines.csv")
    by_key = {r["claim_line_key"]: r for r in lines}
    reversals = [r for r in lines if r["line_status"] == "REVERSAL"]
    assert reversals, "expected some reversals"
    for r in reversals:
        assert r["adjustment_seq"] == "1"
        assert r["claim_line_key"] != r["reverses_claim_line_key"]
        original = by_key[r["reverses_claim_line_key"]]
        assert original["adjustment_seq"] == "0"
        assert Decimal(r["paid_amount"]) == -Decimal(original["paid_amount"])


def test_net_paid_never_negative(batch):
    net = Counter()
    seen = set()
    for r in read(batch[0] / "claim_lines.csv"):
        if r["claim_line_key"] in seen:  # exact duplicate rows are injected on purpose
            continue
        seen.add(r["claim_line_key"])
        net[(r["claim_id"], r["line_number"])] += Decimal(r["paid_amount"])
    assert min(net.values()) >= 0


def test_messy_rows_are_present(batch):
    lines = read(batch[0] / "claim_lines.csv")
    keys = Counter(r["claim_line_key"] for r in lines)
    assert any(n > 1 for n in keys.values()), "expected injected duplicate rows"
    assert any(r["procedure_code"] != r["procedure_code"].strip() for r in lines)
    claims = read(batch[0] / "claims.csv")
    assert any(not is_valid_npi(c["provider_npi"]) for c in claims)


def test_clean_mode_has_no_mess(tmp_path):
    from pipeline.generate import generate as gen
    target, _ = gen(tmp_path, "x1", seed=3, n_members=100, n_providers=20, n_claims=500, messy=False)
    lines = read(target / "claim_lines.csv")
    assert len({r["claim_line_key"] for r in lines}) == len(lines)
    assert all(is_valid_npi(c["provider_npi"]) for c in read(target / "claims.csv"))


def _outside_coverage(target):
    members = {m["member_id"]: m for m in read(target / "members.csv")}
    out = 0
    for c in read(target / "claims.csv"):
        m = members.get(c["member_id"])
        if m is None:
            continue
        end = m["coverage_end"] or "9999-12-31"
        if not (m["coverage_start"] <= c["service_from_date"] <= end):
            out += 1
    return out


def test_clean_claims_fall_inside_member_coverage(tmp_path):
    target, _ = generate(tmp_path, "c1", seed=8, n_members=400, n_providers=40, n_claims=4000, messy=False)
    assert _outside_coverage(target) == 0


def test_messy_claims_outside_coverage_are_rare_but_present(batch):
    target, counts = batch
    out = _outside_coverage(target)
    assert 0 < out < counts["claims"] * 0.01


def test_claim_volume_follows_plan_utilization():
    """Medicare members carry the most claims per member, then Medicaid, then commercial."""
    import random
    from collections import Counter
    from pipeline import generate as g

    rng = random.Random(7)
    members = [{**m, "plan_type": m["plan_type"].strip().upper()} for m in g.make_members(rng, 3000)]
    providers = g.make_providers(rng, 50)
    claims, _ = g.make_claims(rng, members, providers, 30000, messy=False)
    plan_of = {m["member_id"]: m["plan_type"] for m in members}
    per_plan = Counter(plan_of[c["member_id"]] for c in claims)
    heads = Counter(m["plan_type"] for m in members)
    rate = {p: per_plan[p] / heads[p] for p in heads}
    assert rate["MEDICARE"] > rate["MEDICAID"] > rate["COMMERCIAL"]
    assert 1.9 < rate["MEDICARE"] / rate["COMMERCIAL"] < 2.6
