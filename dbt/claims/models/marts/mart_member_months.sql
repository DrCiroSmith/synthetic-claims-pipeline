/* One row per member per covered month inside the reporting window. */
select
    m.member_id,
    m.plan_type,
    gs::date as coverage_month
from {{ ref('stg_members') }} as m
cross join lateral generate_series(
    date_trunc('month', greatest(m.coverage_start, '{{ var("reporting_start") }}'::date)),
    date_trunc('month', least(coalesce(m.coverage_end, '{{ var("reporting_end") }}'::date), '{{ var("reporting_end") }}'::date)),
    interval '1 month'
) as gs
where m.coverage_start <= '{{ var("reporting_end") }}'::date
  and coalesce(m.coverage_end, '{{ var("reporting_end") }}'::date) >= '{{ var("reporting_start") }}'::date
