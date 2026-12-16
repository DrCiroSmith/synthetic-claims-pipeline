/* Paid per member per month by plan type. */
with months as (
    select coverage_month, plan_type, count(*) as member_months
    from {{ ref('mart_member_months') }}
    group by 1, 2
),
paid as (
    select service_month, plan_type, sum(net_paid_amount) as paid_amount, count(distinct claim_id) as claims
    from {{ ref('fct_claim_lines') }}
    group by 1, 2
)
select
    months.coverage_month                                          as month,
    months.plan_type,
    months.member_months,
    coalesce(paid.claims, 0)                                       as claims,
    coalesce(paid.paid_amount, 0)                                  as paid_amount,
    round(coalesce(paid.paid_amount, 0) / months.member_months, 2) as pmpm
from months
left join paid
  on paid.service_month = months.coverage_month
 and paid.plan_type = months.plan_type
