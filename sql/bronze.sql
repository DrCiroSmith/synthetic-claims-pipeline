/* Bronze: raw extract rows exactly as they arrived, every column as text,
   plus load metadata. Append only. Cleaning happens in silver (dbt). */
create schema if not exists bronze;

create table if not exists bronze.load_log (
    batch_id    text        not null,
    table_name  text        not null,
    source_file text        not null,
    row_count   integer     not null,
    loaded_at   timestamptz not null default now(),
    primary key (batch_id, table_name)
);

create table if not exists bronze.members (
    member_id text, first_name text, last_name text, birth_date text, sex text,
    zip_code text, plan_type text, coverage_start text, coverage_end text,
    _batch_id text not null, _source_file text not null, _loaded_at timestamptz not null default now()
);

create table if not exists bronze.providers (
    npi text, provider_name text, entity_type text, specialty text, state text, zip_code text,
    _batch_id text not null, _source_file text not null, _loaded_at timestamptz not null default now()
);

create table if not exists bronze.claims (
    claim_id text, member_id text, provider_npi text, claim_type text, service_from_date text,
    service_to_date text, received_date text, place_of_service text, primary_diagnosis text,
    _batch_id text not null, _source_file text not null, _loaded_at timestamptz not null default now()
);

create table if not exists bronze.claim_lines (
    claim_line_key text, claim_id text, line_number text, adjustment_seq text,
    reverses_claim_line_key text, procedure_code text, modifier text, units text,
    billed_amount text, allowed_amount text, paid_amount text, line_status text,
    adjudicated_date text,
    _batch_id text not null, _source_file text not null, _loaded_at timestamptz not null default now()
);
