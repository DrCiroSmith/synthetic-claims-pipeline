/* One row per member: latest batch wins, codes trimmed and upper cased. */
with ranked as (
    select *,
           row_number() over (partition by trim(member_id) order by _batch_id desc, _loaded_at desc) as rn
    from {{ source('bronze', 'members') }}
)
select
    trim(member_id)                        as member_id,
    initcap(trim(first_name))              as first_name,
    initcap(trim(last_name))               as last_name,
    trim(birth_date)::date                 as birth_date,
    upper(trim(sex))                       as sex,
    trim(zip_code)                         as zip_code,
    upper(trim(plan_type))                 as plan_type,
    trim(coverage_start)::date             as coverage_start,
    nullif(trim(coverage_end), '')::date   as coverage_end,
    _batch_id                              as batch_id
from ranked
where rn = 1
