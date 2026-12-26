"""Run the claims_pipeline DAG on the Docker Compose stack and check what it did.

    docker compose up -d --build
    python3 scripts/airflow_proof.py

Everything goes through the running Airflow scheduler; this script only presses the
buttons (unpause, trigger, clear, backfill) and reads the results from Postgres:

  1. scheduled   unpause the DAG, the scheduler starts the daily run by itself
  2. same batch  clear that run and run it again: nothing may change
  3. retry       MinIO is down on the first try and back for the automatic retry
  4. rerun       MinIO stays down, the run fails, then clearing the failed tasks recovers it
  5. backfill    two past days, one run each

It exits with an error if any run ends in the wrong state or a gold total moves.
Needs only Python 3 and Docker. It ends with the DAG unpaused.
"""

import json
import subprocess
import sys
import time

DAG = "claims_pipeline"
EXPECTED_PAID = "2937227.30"
EXPECTED_LINES = "43098"
EXPECTED_BRONZE = "45442"
report = []


def sh(*args, check=True):
    done = subprocess.run(["docker", "compose", *args], capture_output=True, text=True)
    if check and done.returncode:
        sys.exit(f"docker compose {' '.join(args)} failed:\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
    return done.stdout.strip()


def airflow(*args):
    return sh("exec", "-T", "airflow", "airflow", *args)


def sql(query, db="claims"):
    return sh("exec", "-T", "postgres", "psql", "-U", "claims", "-d", db, "-XtA", "-c", query)


def say(line=""):
    print(line, flush=True)
    report.append(line)


def need(ok, what):
    if not ok:
        sys.exit(f"CHECK FAILED: {what}")
    say(f"- ok: {what}")


def run_state(run_id):
    return sql(f"select state from dag_run where dag_id='{DAG}' and run_id='{run_id}'", "airflow")


def task_state(run_id, task):
    """State and try number of one task, such as ('up_for_retry', 1)."""
    out = sql(f"select coalesce(state, 'none'), try_number from task_instance where dag_id='{DAG}' "
              f"and run_id='{run_id}' and task_id='{task}'", "airflow")
    state, tries = out.split("|") if out else ("none", "0")
    return state, int(tries)


def wait(what, test, seconds=600):
    end = time.time() + seconds
    while time.time() < end:
        got = test()
        if got:
            return got
        time.sleep(3)
    sys.exit(f"TIMED OUT waiting for: {what}")


def finish(run_id):
    return wait(f"{run_id} to finish", lambda: (s := run_state(run_id)) in ("success", "failed") and s)


def show_tasks(run_id):
    rows = sql("select task_id, state, try_number, round(duration::numeric, 1) from task_instance "
               f"where dag_id='{DAG}' and run_id='{run_id}' order by start_date nulls last", "airflow")
    say(f"\nRun `{run_id}`: {run_state(run_id)}\n")
    say("| Task | State | Try | Seconds |\n|---|---|---|---|")
    for row in rows.splitlines():
        say("| " + " | ".join(row.split("|")) + " |")
    say()


def gold():
    """Totals plus a fingerprint of every row in the fact table and the PMPM mart."""
    return sql("select sum(net_paid_amount), count(*), md5(string_agg(f::text, '|' order by claim_line_id)), "
               "(select md5(string_agg(p::text, '|' order by p::text)) from gold.mart_pmpm p) "
               "from gold.fct_claim_lines f")


def bronze():
    return sql("select _batch_id, count(*) from bronze.claim_lines group by 1 order by 1")


def check_gold(before=None):
    now = gold()
    paid, lines = now.split("|")[:2]
    need((paid, lines) == (EXPECTED_PAID, EXPECTED_LINES), f"gold net paid {paid} on {lines} lines, as published")
    if before:
        need(now == before, "every row of the gold fact table and PMPM mart is unchanged")
    return now


def trigger(day):
    run_id = f"proof_{day}"
    airflow("dags", "trigger", DAG, "--exec-date", day, "--run-id", run_id)
    return run_id


def clear(day, *extra):
    airflow("tasks", "clear", DAG, "--start-date", day, "--end-date", f"{day}T23:59:59", "--yes", *extra)


def main():
    wait("the scheduler to be healthy",
         lambda: "claims_pipeline" in sh("exec", "-T", "airflow", "airflow", "dags", "list", check=False)
         and sql("select count(*) from job where job_type='SchedulerJob' and state='running' "
                 "and latest_heartbeat > now() - interval '30 seconds'", "airflow") != "0")
    version = airflow("version").splitlines()[-1]
    executor = airflow("config", "get-value", "core", "executor").splitlines()[-1]
    errors = json.loads(airflow("dags", "list-import-errors", "-o", "json") or "[]")
    say(f"# Airflow run of `{DAG}`\n")
    say(f"Airflow {version}, {executor}, `airflow standalone` (scheduler and web server) in Docker Compose "
        "with Postgres and MinIO.\n")
    need(errors == [], "the DAG file imports without errors")

    say("\n## 1. Scheduled run\n")
    airflow("dags", "unpause", DAG)
    run_id = wait("the scheduler to create a run", lambda: sql(
        f"select run_id from dag_run where dag_id='{DAG}' and run_type='scheduled' order by id limit 1", "airflow"))
    need(finish(run_id) == "success", "the scheduler started the daily run by itself and it succeeded")
    show_tasks(run_id)
    first = check_gold()
    landed = bronze()
    need(landed.endswith(f"|{EXPECTED_BRONZE}") and "\n" not in landed, f"bronze holds one batch of {EXPECTED_BRONZE} lines")

    say("\n## 2. The same batch again\n")
    day = sql(f"select to_char(execution_date at time zone 'UTC', 'YYYY-MM-DD') from dag_run where run_id='{run_id}'", "airflow")
    clear(day)
    wait("the cleared run to start", lambda: run_state(run_id) in ("queued", "running"), 60)
    need(finish(run_id) == "success", "the same run was cleared, ran all five tasks again and succeeded")
    show_tasks(run_id)
    need(task_state(run_id, "load_bronze")[1] == 2, "load_bronze really ran a second time")
    need(bronze() == landed, "bronze row counts are unchanged, the batch was not loaded twice")
    check_gold(first)

    say("\n## 3. A failure the automatic retry fixes\n")
    sh("stop", "minio")
    run_id = trigger("2025-12-01")
    wait("land_in_minio to fail once", lambda: task_state(run_id, "land_in_minio")[0] == "up_for_retry")
    need(True, "MinIO stopped on purpose: land_in_minio failed its first try and Airflow scheduled a retry")
    sh("start", "minio")
    need(finish(run_id) == "success", "MinIO back up: the retry ran by itself after 2 minutes and the run succeeded")
    show_tasks(run_id)
    need(task_state(run_id, "land_in_minio") == ("success", 2), "land_in_minio succeeded on try 2")
    check_gold(first)

    say("\n## 4. A failure that needs a rerun\n")
    sh("stop", "minio")
    run_id = trigger("2025-12-02")
    need(finish(run_id) == "failed", "MinIO stayed down: both tries failed and the run was marked failed")
    show_tasks(run_id)
    need(task_state(run_id, "load_bronze")[0] == "upstream_failed", "nothing after the failed step ran")
    check_gold(first)
    generated = task_state(run_id, "generate_extract")
    sh("start", "minio")
    clear("2025-12-02", "--only-failed")
    wait("the cleared run to start", lambda: run_state(run_id) in ("queued", "running"), 60)
    need(finish(run_id) == "success", "MinIO back up: clearing only the failed tasks recovered the run")
    show_tasks(run_id)
    need(task_state(run_id, "generate_extract") == generated, "generate_extract had already succeeded and did not run again")
    check_gold(first)

    say("\n## 5. Backfill of two past days\n")
    airflow("dags", "backfill", DAG, "--start-date", "2025-12-30", "--end-date", "2025-12-31")
    runs = sql(f"select run_id, state from dag_run where dag_id='{DAG}' and run_type='backfill' order by execution_date", "airflow")
    say("```\n" + runs + "\n```")
    need(runs.count("|success") == 2 and len(runs.splitlines()) == 2, "one run per day, both succeeded")
    check_gold(first)
    say("\nBronze claim lines per batch:\n\n```\n" + bronze() + "\n```")
    say("\nAll checks passed.")


if __name__ == "__main__":
    try:
        main()
    finally:
        with open("airflow-proof.md", "w") as fh:
            fh.write("\n".join(report) + "\n")
