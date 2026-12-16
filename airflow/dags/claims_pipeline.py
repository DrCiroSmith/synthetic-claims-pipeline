"""Daily synthetic claims pipeline.

generate extract, land in MinIO, load Postgres bronze, dbt run (silver, gold), dbt test.
Each run lands a full extract as a new batch; silver keeps the latest batch per key.
"""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

PROJECT = "/opt/project"
LANDING = "/tmp/landing"
DBT = "/home/airflow/dbt-venv/bin/dbt"
DBT_DIR = f"{PROJECT}/dbt/claims"
DBT_ARGS = (f"--project-dir {DBT_DIR} --profiles-dir {DBT_DIR} "
            "--target-path /tmp/dbt-target --log-path /tmp/dbt-logs")
BATCH = "{{ ds_nodash }}"

with DAG(
    dag_id="claims_pipeline",
    start_date=datetime(2025, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["claims", "medallion", "dbt"],
) as dag:
    generate_extract = BashOperator(
        task_id="generate_extract",
        bash_command=f"cd {PROJECT} && python -m pipeline.generate --out {LANDING} --batch-id {BATCH}",
    )
    land_in_minio = BashOperator(
        task_id="land_in_minio",
        bash_command=f"cd {PROJECT} && python -m pipeline.land --src {LANDING} --batch-id {BATCH}",
    )
    load_bronze = BashOperator(
        task_id="load_bronze",
        bash_command=f"cd {PROJECT} && python -m pipeline.load_bronze --from-s3 --batch-id {BATCH}",
    )
    dbt_run = BashOperator(task_id="dbt_run", bash_command=f"{DBT} run {DBT_ARGS}")
    dbt_test = BashOperator(task_id="dbt_test", bash_command=f"{DBT} test {DBT_ARGS}")

    generate_extract >> land_in_minio >> load_bronze >> dbt_run >> dbt_test
