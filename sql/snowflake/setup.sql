/* Snowflake objects for the claims pipeline. Run once in a Snowsight worksheet as
   ACCOUNTADMIN. Safe to run again: every statement is "if not exists" or a grant.

   Needs a trial account on Enterprise edition. Edit nothing to use the defaults.
   For a second environment, replace claims_dev everywhere in this file. */

use role accountadmin;

/* Spending guard: 40 credits for the whole trial, never reset. It covers warehouses
   only, not serverless features, and this pipeline uses no serverless features. */
create resource monitor if not exists claims_trial_cap with
    credit_quota = 40
    frequency = never
    start_timestamp = immediately
    triggers
        on 50 percent do notify
        on 90 percent do suspend
        on 100 percent do suspend_immediate;

create warehouse if not exists claims_wh with
    warehouse_size = 'XSMALL'
    auto_suspend = 60
    auto_resume = true
    initially_suspended = true
    resource_monitor = claims_trial_cap
    statement_timeout_in_seconds = 300;

/* One role per job: load bronze, build silver and gold, read gold. */
create role if not exists claims_loader;
create role if not exists claims_transformer;
create role if not exists claims_reader;
grant role claims_loader to role sysadmin;
grant role claims_transformer to role sysadmin;
grant role claims_reader to role sysadmin;
grant usage on warehouse claims_wh to role claims_loader;
grant usage on warehouse claims_wh to role claims_transformer;
grant usage on warehouse claims_wh to role claims_reader;

create database if not exists claims_dev;
use database claims_dev;
create schema if not exists bronze;
create schema if not exists silver;
create schema if not exists gold;

grant usage on database claims_dev to role claims_loader;
grant usage on database claims_dev to role claims_transformer;
grant usage on database claims_dev to role claims_reader;

/* The loader creates and fills the raw tables and nothing else. */
grant usage, create table, create stage on schema bronze to role claims_loader;

/* dbt reads bronze and owns what it builds in silver and gold. */
grant usage on schema bronze to role claims_transformer;
grant select on all tables in schema bronze to role claims_transformer;
grant select on future tables in schema bronze to role claims_transformer;
grant usage, create table, create view on schema silver to role claims_transformer;
grant usage, create table, create view on schema gold to role claims_transformer;

/* The reader sees finished tables only. */
grant usage on schema gold to role claims_reader;
grant select on all tables in schema gold to role claims_reader;
grant select on future tables in schema gold to role claims_reader;
