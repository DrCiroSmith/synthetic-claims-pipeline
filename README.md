# Synthetic Healthcare Claims Pipeline

[![ci](https://github.com/DrCiroSmith/synthetic-claims-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/DrCiroSmith/synthetic-claims-pipeline/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![dbt 1.10+](https://img.shields.io/badge/dbt-1.10%2B-FF694B)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1)
![Airflow DAG: run on Docker Compose](https://img.shields.io/badge/Airflow%20DAG-run%20on%20Docker%20Compose-017CEE)
![MIT license](https://img.shields.io/badge/license-MIT-lightgrey)

![Claim rows flowing through the bronze, silver and gold layers](docs/media/pipeline-readme.webp)

A small, end to end healthcare claims pipeline I built to show how I design and test a medallion data platform: a seeded synthetic claims extract loads into a Postgres bronze layer, and dbt builds the cleaned silver layer and the gold reporting marts. Every layer is covered by tests, and GitHub Actions runs generate, load and build on every push.

The repository also holds an Airflow DAG that schedules the same steps, with MinIO as the landing store and a Docker Compose file to start it all. A GitHub Actions job starts that stack and runs the DAG through the Airflow scheduler: a scheduled run, a repeat of the same batch, a failed step with its retry and rerun, and a two day backfill.

All data is synthetic. There is no real patient, member or provider information anywhere in this repository.

## What it produces

The default run (seed 42) produces these numbers: 45,442 claim line events land in bronze, 242 duplicate rows and 1,219 reversals are handled in silver, 122 claims are quarantined with a reason, and 43,098 clean lines reach gold. Gold net paid for 2025 ($2,937,227.30) matches silver and the PMPM mart to the cent.

Claim volume per member differs by plan so that cost per member keeps a realistic order: Medicare highest, then Medicaid, then commercial. The ratios follow 2023 spending per enrollee in the CMS National Health Expenditure Accounts ([totals](https://www.hhs.gov/guidance/document/national-health-expenditure-nhe-fact-sheet), [enrollment](https://www.healthaffairs.org/cms/10.1377/he20241230.971146/asset/nhe23-press-event-final.pdf)). The data itself stays synthetic.

![Cost per member per month by plan type, 2025](docs/media/pmpm.png)

The animation and thumbnails are drawn from the pipeline's tables by `scripts/render_film.py`, and this chart by `scripts/render_promo.py` (both need Pillow, NumPy and ffmpeg; not part of the pipeline itself).

## Architecture

```mermaid
flowchart LR
    G[generate.py<br/>seeded synthetic extract] --> M[(MinIO<br/>landing bucket)]
    M --> B[(Postgres bronze<br/>raw text + load metadata)]
    B --> S[(silver<br/>dbt staging + intermediate)]
    S --> GD[(gold<br/>dbt marts)]
    A{{Airflow DAG}} -.orchestrates.-> G & M & B & S & GD
```

| Layer | Where | What it holds |
|---|---|---|
| Landing | MinIO bucket `landing`, `claims/<batch_id>/*.csv` | The extract exactly as delivered |
| Bronze | Postgres schema `bronze` | Every row as text, plus `_batch_id`, `_source_file`, `_loaded_at`. Append only. `bronze.load_log` makes reloads safe. |
| Silver | Postgres schema `silver` (dbt) | Typed, trimmed, deduplicated records; claim lines netted after reversals; claims validated and quarantined when they fail checks |
| Gold | Postgres schema `gold` (dbt) | Fact and dimension tables, member months, PMPM, provider spend, data quality report |

## What the pipeline handles

I made the generator produce the kinds of problems real claims extracts have, so the silver layer does real work:

- **Reversals and replacements.** About 3% of paid lines are reversed. A reversal is its own row with its own key (`claim_id-line-1`) that points back to the original (`claim_id-line-0`) and carries the negative amounts. About half of reversed lines get a corrected replacement (`claim_id-line-2`). Silver nets all events of a line into its final state, so a reversed line nets to zero and a replaced line nets to the replacement.
- **Checksum valid NPIs.** Provider NPIs are random 10 digit numbers whose last digit is the Luhn check digit over `80840` plus the first 9 digits, the same rule CMS uses. The check is implemented twice, in Python (`pipeline/npi.py`) and in SQL (`dbt/claims/macros/npi_is_valid.sql`), and both are tested. These numbers are not looked up anywhere; any match with a real NPI is a coincidence.
- **Messy rows on purpose.** Exact duplicate lines, stray whitespace and lower case codes, claims for unknown members, claims whose NPI fails the check digit, and claims dated outside the member's coverage. Bad claims are not dropped silently: `int_claims_validated` flags them with a reason and `rpt_data_quality` counts them.

The default run is laptop sized: 2,000 members, 300 providers, 20,000 claims and about 46,000 claim line events. It finishes in seconds.

## Run it with Docker

Requires Docker with Compose. This setup runs in GitHub Actions whenever the pipeline, the DAG or the Docker files change in a pull request. The steps under "Run it without Docker" are the ones GitHub Actions runs on every push.

```bash
cp .env.example .env   # optional: docker-compose.yml has the same defaults built in
docker compose up -d --build
```

- Airflow: http://localhost:8080 (user `admin`, password printed in the `airflow` container log by `airflow standalone`)
- MinIO console: http://localhost:9001 (`minioadmin` / `minioadmin` unless changed in `.env`)
- Postgres: `localhost:5432`, database `claims`

Unpause and trigger the `claims_pipeline` DAG. Its tasks are:

`generate_extract` → `land_in_minio` → `load_bronze` → `dbt_run` → `dbt_test`

Then query the results, for example:

```sql
select * from gold.mart_pmpm order by month, plan_type;
select * from gold.rpt_data_quality;
```

## Run it without Docker

Requires Python 3.12, dbt 1.10 or newer (installed by `requirements.txt`), a Postgres you can reach, and the `psql` client. The connection comes from the standard `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` and `PGDATABASE` variables.

```bash
pip install -r requirements.txt
python -m pipeline.generate --out data/landing --batch-id 20251231
python -m pipeline.load_bronze --src data/landing --batch-id 20251231
cd dbt/claims && dbt build --profiles-dir .
```

## Run it on Snowflake (written, not yet run)

The same dbt project has a second target for Snowflake. **I have not run it on Snowflake yet**, so every result on this page comes from PostgreSQL. GitHub Actions compiles the models for Snowflake, parses the SQL in the Snowflake dialect and tests the loader against a stand in. None of that replaces a real run.

1. In a Snowflake account on Enterprise edition, run `sql/snowflake/setup.sql` as ACCOUNTADMIN. It creates one extra small warehouse with a 40 credit limit, the database `claims_dev`, and separate roles to load, transform and read.
2. Create a key pair and add the public key to your user (`alter user ... set rsa_public_key = '...'`). Keep the private key out of the repository.
3. Set `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER` and `SNOWFLAKE_PRIVATE_KEY_PATH`, then load, build and compare:

```bash
pip install -r requirements-snowflake.txt
python -m pipeline.generate --out data/landing --batch-id 20251231
python -m pipeline.load_snowflake --src data/landing --batch-id 20251231
(cd dbt/claims && dbt build --target snowflake --profiles-dir .)
python -m pipeline.compare_engines snapshot --engine postgres --out data/compare/postgres.json
python -m pipeline.compare_engines snapshot --engine snowflake --out data/compare/snowflake.json
python -m pipeline.compare_engines diff data/compare/postgres.json data/compare/snowflake.json
```

The last command compares row counts, totals, all 144 monthly cost per member values and every provider total, and fails if any value differs. Snowflake does not enforce primary keys on standard tables, so the loader checks `load_log` itself and the comparison counts any batch that was loaded twice.

## Tests

| Where | What it checks |
|---|---|
| `tests/test_npi.py` | Check digit against the CMS published example, rejection of bad values, every single digit change caught |
| `tests/test_generate.py` | Same seed gives byte identical files, header contract, unique valid provider NPIs, reversal keys and mirrored amounts, net paid never negative, clean claims fall inside member coverage, injected mess is present |
| `tests/test_bronze_load.py` | Row counts land exactly, a rerun of the same batch is skipped, a file with the wrong header is rejected, unsafe batch ids are refused, the MinIO download folder is cleaned up (database tests run in their own throwaway database) |
| `tests/test_page_numbers.py` | The six payment rows on the web page are in the generated file, add up to $377.34 as they arrive and $165.29 once corrected, and each crossed out row is wrong for the reason printed beside it |
| `tests_snowflake/` | Snowflake loader and comparison against a stand in: a short load is rolled back, a bad file is refused before upload, a repeat adds nothing, a one cent difference is reported. Not a run on Snowflake |
| dbt schema tests | Uniqueness, not null, accepted values and relationships on every key; custom `valid_npi`, `non_negative` and `unique_combination` generic tests |
| dbt singular tests | Every reversal mirrors its original; gold net paid reconciles exactly to silver and to PMPM; no gold service falls outside member coverage; reloading a batch is not counted as duplication |

```bash
python -m pytest -q
python -m pytest -q tests_snowflake
cd dbt/claims && dbt test --profiles-dir .
```

GitHub Actions runs pytest, a full generate and load, and `dbt build` against the runner's PostgreSQL on every push. It then checks every pipeline number on the web page against the tables (`scripts/page_numbers.py --check`), and tests the page itself in a browser at phone, tablet and laptop widths (`site/tests/`).

## Data dictionary

### Gold

**`gold.fct_claim_lines`**: one row per claim line (final state), validated claims only.

| Column | Description |
|---|---|
| `claim_line_id` | `claim_id-line_number`, the grain |
| `claim_id`, `line_number` | Claim header and line |
| `member_id` | Member on the claim |
| `provider_npi` | Billing provider NPI (check digit valid) |
| `plan_type` | COMMERCIAL, MEDICARE or MEDICAID |
| `claim_type` | PROFESSIONAL or INSTITUTIONAL |
| `place_of_service` | CMS place of service code |
| `primary_diagnosis` | ICD 10 CM code |
| `service_from_date`, `service_month` | Date of service and its month |
| `procedure_code`, `units` | Procedure and units from the latest adjudication |
| `final_line_status` | PAID, DENIED or REVERSED |
| `was_reversed` | True when any reversal touched the line |
| `adjudication_count` | Number of adjudication events (1 to 3) |
| `net_billed_amount`, `net_allowed_amount`, `net_paid_amount` | Sums across all events of the line |
| `last_adjudicated_date` | Date of the latest event |

**`gold.dim_members`**: one row per member (demographics, plan type, coverage dates).

**`gold.dim_providers`**: one row per valid NPI (name, INDIVIDUAL or ORGANIZATION, specialty, location).

**`gold.mart_member_months`**: one row per member per covered month in the reporting window (`reporting_start` and `reporting_end` dbt vars).

**`gold.mart_pmpm`**: per month and plan type: member months, claims, paid amount and paid per member per month. Paid is assigned by service month.

**`gold.mart_provider_spend`**: per provider: claims, claim lines, paid amount, paid per claim.

**`gold.rpt_data_quality`**: counts of quarantined claims by reason, duplicate claim line rows inside the latest batch, and reversed lines.

### Silver

| Model | Grain | Notes |
|---|---|---|
| `stg_members`, `stg_providers`, `stg_claims` | One row per business key | Latest batch wins; codes trimmed and upper cased; types cast |
| `stg_claim_lines` | One row per adjudication event (`claim_line_key`) | Exact duplicates removed; reversals keep their own key |
| `int_claim_lines_netted` | One row per claim line | Events netted into the final state |
| `int_claims_validated` | One row per claim | `member_found`, `provider_found`, `npi_is_valid`, `within_coverage`, `quarantine_reason` (INVALID_NPI, UNKNOWN_PROVIDER, UNKNOWN_MEMBER, OUTSIDE_COVERAGE), `is_quarantined` |

### Landing files

| File | Key | Columns |
|---|---|---|
| `members.csv` | `member_id` | name, birth date, sex, ZIP, plan type, coverage start and end |
| `providers.csv` | `npi` | name, entity type (1 individual, 2 organization), specialty, state, ZIP |
| `claims.csv` | `claim_id` | member, provider NPI, claim type, service and received dates, place of service, primary diagnosis |
| `claim_lines.csv` | `claim_line_key` | claim, line number, adjustment sequence (0 original, 1 reversal, 2 replacement), reversed key, procedure, modifier, units, billed, allowed, paid, status, adjudicated date |

## Repository layout

```
pipeline/            generator, MinIO landing, bronze loader, NPI helpers
sql/bronze.sql       bronze schema and load log
sql/snowflake/       Snowflake setup and bronze schema (written, not yet run)
dbt/claims/          dbt project: staging, intermediate, marts, macros, tests
airflow/dags/        Airflow DAG
docker/              Airflow image, Postgres init script
tests/               pytest suite
scripts/             render_film.py: animation and thumbnails; render_promo.py: README chart;
                     page_numbers.py: numbers for the web page, read from the tables
site/                the web page (Next.js), with its numbers in site/figures/
docs/media/          README animation, chart and thumbnail
```

## Design notes

- Bronze stores everything as text so a bad value never blocks a load; typing and validation happen in silver where failures are visible and tested.
- Loads are idempotent per batch through `bronze.load_log`, so a retried Airflow task cannot double count.
- dbt runs in its own virtualenv inside the Airflow image to keep the two dependency trees apart.
- The fee schedule, names and codes in the generator are made up or generic and exist only to give the data a realistic shape.

## License

MIT
