"""Load one landed batch into the Postgres bronze schema.

Uses the psql client (connection from the standard PGHOST, PGPORT, PGUSER,
PGPASSWORD and PGDATABASE variables) so each table loads with COPY inside a
single transaction. A batch that is already in bronze.load_log is skipped,
so rerunning the task is safe.
"""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from pipeline.generate import FILES

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def psql(sql=None, file=None, variables=None):
    cmd = ["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-tA"]
    for k, v in (variables or {}).items():
        cmd += ["-v", f"{k}={v}"]
    cmd += ["-f", str(file)] if file else ["-c", sql]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


def ensure_schema():
    psql(file=SQL_DIR / "bronze.sql")


def already_loaded(batch_id, table):
    out = psql(f"select count(*) from bronze.load_log where batch_id = '{batch_id}' and table_name = '{table}'")
    return out == "1"


def load_table(batch_dir, batch_id, table):
    cols = FILES[table]
    csv_path = Path(batch_dir) / f"{table}.csv"
    with open(csv_path) as fh:
        header = fh.readline().strip().split(",")
    if header != cols:
        raise ValueError(f"{csv_path} header does not match the expected column list")
    col_list = ", ".join(cols)
    script = f"""
begin;
create temp table _stage ({", ".join(c + " text" for c in cols)}) on commit drop;
\\copy _stage from '{csv_path}' with (format csv, header true)
insert into bronze.{table} ({col_list}, _batch_id, _source_file)
select {col_list}, :'batch_id', :'source_file' from _stage;
insert into bronze.load_log (batch_id, table_name, source_file, row_count)
select :'batch_id', '{table}', :'source_file', count(*) from _stage;
commit;
"""
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as tmp:
        tmp.write(script)
    try:
        psql(file=tmp.name, variables={"batch_id": batch_id, "source_file": csv_path.name})
    finally:
        os.unlink(tmp.name)


def check_batch_id(batch_id):
    if not (isinstance(batch_id, str) and batch_id.isascii() and batch_id.isalnum()):
        raise ValueError("batch id must be ASCII letters and digits only")


def load_batch(batch_dir, batch_id):
    check_batch_id(batch_id)
    ensure_schema()
    results = {}
    for table in FILES:
        if already_loaded(batch_id, table):
            results[table] = "skipped (already loaded)"
            continue
        load_table(batch_dir, batch_id, table)
        results[table] = psql(
            f"select row_count from bronze.load_log where batch_id = '{batch_id}' and table_name = '{table}'")
    return results


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--batch-id", required=True)
    p.add_argument("--src", default="data/landing", help="local landing folder")
    p.add_argument("--from-s3", action="store_true", help="download the batch from MinIO first")
    args = p.parse_args(argv)
    check_batch_id(args.batch_id)
    src, scratch = args.src, None
    try:
        if args.from_s3:
            from pipeline import land

            scratch = src = tempfile.mkdtemp(prefix="landing_")
            land.download_batch(os.environ.get("LANDING_BUCKET", "landing"), args.batch_id, src)
        for table, result in load_batch(Path(src) / args.batch_id, args.batch_id).items():
            print(f"bronze.{table}: {result}")
    finally:
        if scratch:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
