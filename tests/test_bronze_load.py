"""Integration test: needs a reachable Postgres through the PG* variables.
It works in its own throwaway database and is skipped when none is available."""
import os
import shutil
import subprocess
import uuid

import pytest

from pipeline.generate import FILES, generate

pytestmark = pytest.mark.skipif(shutil.which("psql") is None, reason="psql client not installed")


def _can_connect():
    r = subprocess.run(["psql", "-X", "-tAc", "select 1", "-d", "postgres"], capture_output=True, text=True)
    return r.returncode == 0


@pytest.fixture(scope="module")
def scratch_db():
    if not _can_connect():
        pytest.skip("no Postgres reachable through PG* variables")
    name = f"claims_pytest_{uuid.uuid4().hex[:8]}"
    subprocess.run(["createdb", name], check=True)
    old = os.environ.get("PGDATABASE")
    os.environ["PGDATABASE"] = name
    yield name
    if old is None:
        os.environ.pop("PGDATABASE")
    else:
        os.environ["PGDATABASE"] = old
    subprocess.run(["dropdb", "--if-exists", name], check=True)


def test_load_counts_and_rerun_is_skipped(scratch_db, tmp_path):
    from pipeline.load_bronze import load_batch, psql

    target, counts = generate(tmp_path, "20250102", seed=5, n_members=200, n_providers=40, n_claims=1000)
    first = load_batch(target, "20250102")
    assert {t: int(v) for t, v in first.items()} == counts
    for table in FILES:
        assert int(psql(f"select count(*) from bronze.{table}")) == counts[table]
    second = load_batch(target, "20250102")
    assert all(v.startswith("skipped") for v in second.values())
    assert int(psql("select count(*) from bronze.claim_lines")) == counts["claim_lines"]


def test_bad_header_is_rejected(scratch_db, tmp_path):
    from pipeline.load_bronze import ensure_schema, load_table

    target, _ = generate(tmp_path, "20250103", seed=6, n_members=50, n_providers=10, n_claims=50)
    path = target / "members.csv"
    text = path.read_text().split("\n", 1)
    path.write_text(text[0].replace("plan_type", "plan") + "\n" + text[1])
    ensure_schema()
    with pytest.raises(ValueError):
        load_table(target, "20250103", "members")


def test_rejects_unsafe_batch_id(tmp_path):
    from pipeline.load_bronze import load_batch

    with pytest.raises(ValueError):
        load_batch(tmp_path, "x'; drop schema bronze cascade; --")


def test_s3_download_folder_is_removed(monkeypatch, tmp_path):
    import pipeline.land
    import pipeline.load_bronze as lb

    seen = {}

    def fake_download(bucket, batch_id, local_dir, client=None):
        seen["dir"] = local_dir
        (tmp_path / "marker").write_text("x")

    monkeypatch.setattr(pipeline.land, "download_batch", fake_download)
    monkeypatch.setattr(lb, "load_batch", lambda d, b: {})
    lb.main(["--batch-id", "20250104", "--from-s3"])
    assert not os.path.exists(seen["dir"])
