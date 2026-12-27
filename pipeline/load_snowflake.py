"""Load one generated batch into the Snowflake bronze schema.

Each CSV file is uploaded to the internal stage bronze.landing and copied into its table
as text, with the same load columns as the PostgreSQL loader. The rows and the entry in
bronze.load_log are committed together. A table whose batch is already in the log is
skipped, so running the same batch again adds nothing.

Written for one run at a time: Snowflake does not enforce unique keys, so two runs of the
same batch at the same moment could both load it. compare_engines.py checks for that.

Sign in is by key pair, from SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER and
SNOWFLAKE_PRIVATE_KEY_PATH. Run sql/snowflake/setup.sql in the account first.
"""

import argparse
import csv
import os
from pathlib import Path

from pipeline.generate import FILES
from pipeline.load_bronze import check_batch_id

SQL_DIR = Path(__file__).resolve().parent.parent / "sql" / "snowflake"
FILE_FORMAT = "(type = csv, skip_header = 1, field_optionally_enclosed_by = '\"')"


def connect(role):
    names = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PRIVATE_KEY_PATH")
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        raise SystemExit(f"set {', '.join(missing)} first")
    import snowflake.connector  # imported here so PostgreSQL runs do not need the package

    options = {}
    if os.environ.get("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE"):
        options["private_key_file_pwd"] = os.environ["SNOWFLAKE_PRIVATE_KEY_PASSPHRASE"]
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role=role,
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "CLAIMS_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "CLAIMS_DEV"),
        schema="BRONZE",
        session_parameters={"QUERY_TAG": "claims_pipeline_load"},
        **options,
    )


def count_rows(csv_path, table):
    """Rows in the file. Stops on a wrong header or a row with a missing or extra field.

    COPY with a column list ignores the number of fields in a row, so it is checked here.
    """
    cols = FILES[table]
    with open(csv_path, newline="") as fh:
        reader = csv.reader(fh)
        if next(reader, None) != cols:
            raise ValueError(f"{csv_path} header does not match the expected column list")
        n = 0
        for n, row in enumerate(reader, start=1):
            if len(row) != len(cols):
                raise ValueError(f"{csv_path} data row {n} has {len(row)} fields, expected {len(cols)}")
    return n


def already_loaded(cur, batch_id, table):
    cur.execute("select count(*) from load_log where batch_id = %s and table_name = %s", (batch_id, table))
    return cur.fetchone()[0] > 0


def load_table(cur, csv_path, batch_id, table):
    expected = count_rows(csv_path, table)
    cols = FILES[table]
    folder = f"@landing/claims/{batch_id}"
    uri = "file://" + Path(csv_path).resolve().as_posix().replace("'", "\\'")
    cur.execute(f"put '{uri}' {folder}/ auto_compress = true overwrite = true")
    cur.execute("begin")
    try:
        # force: load_log decides what is loaded, not the stage's own memory of past files.
        cur.execute(
            f"copy into {table} ({', '.join(cols)}, _batch_id, _source_file)\n"
            f"from (select {', '.join(f'${i}' for i in range(1, len(cols) + 1))}, "
            f"'{batch_id}', '{table}.csv' from {folder}/{table}.csv.gz)\n"
            f"file_format = {FILE_FORMAT} on_error = abort_statement force = true"
        )
        cur.execute(f"select count(*) from {table} where _batch_id = %s", (batch_id,))
        loaded = cur.fetchone()[0]
        if loaded != expected:
            raise RuntimeError(f"{table}: {loaded} rows in bronze for batch {batch_id}, {expected} in the file")
        cur.execute(
            "insert into load_log (batch_id, table_name, source_file, row_count) values (%s, %s, %s, %s)",
            (batch_id, table, f"{table}.csv", loaded),
        )
        cur.execute("commit")
    except BaseException:
        cur.execute("rollback")
        raise
    return loaded


def load_batch(conn, batch_dir, batch_id):
    check_batch_id(batch_id)
    conn.execute_string((SQL_DIR / "bronze.sql").read_text())
    results = {}
    cur = conn.cursor()
    try:
        for table in FILES:
            if already_loaded(cur, batch_id, table):
                results[table] = "skipped (already loaded)"
            else:
                results[table] = load_table(cur, Path(batch_dir) / f"{table}.csv", batch_id, table)
    finally:
        cur.close()
    return results


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--batch-id", required=True)
    p.add_argument("--src", default="data/landing", help="folder that holds <batch id>/*.csv")
    args = p.parse_args(argv)
    check_batch_id(args.batch_id)
    conn = connect("CLAIMS_LOADER")
    try:
        for table, result in load_batch(conn, Path(args.src, args.batch_id), args.batch_id).items():
            print(f"bronze.{table}: {result}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
