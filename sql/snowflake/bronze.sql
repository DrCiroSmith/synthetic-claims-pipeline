/* Bronze on Snowflake: the same tables as sql/bronze.sql, every extract column as text.
   Snowflake does not enforce primary keys on standard tables, so load_log declares none.
   pipeline/load_snowflake.py checks the log itself before it loads a table. */
create table if not exists load_log (
    batch_id    varchar        not null,
    table_name  varchar        not null,
    source_file varchar        not null,
    row_count   integer        not null,
    loaded_at   timestamp_tz   not null default current_timestamp()
);

create table if not exists members (
    member_id varchar, first_name varchar, last_name varchar, birth_date varchar, sex varchar,
    zip_code varchar, plan_type varchar, coverage_start varchar, coverage_end varchar,
    _batch_id varchar not null, _source_file varchar not null,
    _loaded_at timestamp_tz not null default current_timestamp()
);

create table if not exists providers (
    npi varchar, provider_name varchar, entity_type varchar, specialty varchar, state varchar, zip_code varchar,
    _batch_id varchar not null, _source_file varchar not null,
    _loaded_at timestamp_tz not null default current_timestamp()
);

create table if not exists claims (
    claim_id varchar, member_id varchar, provider_npi varchar, claim_type varchar, service_from_date varchar,
    service_to_date varchar, received_date varchar, place_of_service varchar, primary_diagnosis varchar,
    _batch_id varchar not null, _source_file varchar not null,
    _loaded_at timestamp_tz not null default current_timestamp()
);

create table if not exists claim_lines (
    claim_line_key varchar, claim_id varchar, line_number varchar, adjustment_seq varchar,
    reverses_claim_line_key varchar, procedure_code varchar, modifier varchar, units varchar,
    billed_amount varchar, allowed_amount varchar, paid_amount varchar, line_status varchar,
    adjudicated_date varchar,
    _batch_id varchar not null, _source_file varchar not null,
    _loaded_at timestamp_tz not null default current_timestamp()
);

create stage if not exists landing;
