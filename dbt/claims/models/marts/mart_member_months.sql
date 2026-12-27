/* One row per member per covered month inside the reporting window. */
with months as (
    {{ month_spine(var("reporting_start"), var("reporting_end")) }}
)
select
    m.member_id,
    m.plan_type,
    months.coverage_month
from {{ ref('stg_members') }} as m
join months
  on months.coverage_month >= date_trunc('month', m.coverage_start)::date
 and months.coverage_month <= coalesce(m.coverage_end, '{{ var("reporting_end") }}'::date)
where m.coverage_start <= '{{ var("reporting_end") }}'::date
  and coalesce(m.coverage_end, '{{ var("reporting_end") }}'::date) >= '{{ var("reporting_start") }}'::date
