FROM apache/airflow:2.10.5-python3.12

USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client \
 && apt-get clean

USER airflow
# dbt lives in its own virtualenv so its dependencies never clash with Airflow's.
RUN python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir "dbt-core>=1.10,<2" "dbt-postgres>=1.9,<2" \
 && pip install --no-cache-dir "apache-airflow==2.10.5" boto3
