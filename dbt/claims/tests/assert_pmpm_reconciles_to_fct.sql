/* Every paid dollar in the facts must show up in PMPM. A claim whose
   month and plan have no member months would silently vanish here. */
select p.paid, f.paid
from (select coalesce(sum(paid_amount), 0) as paid from {{ ref('mart_pmpm') }}) as p
cross join (select coalesce(sum(net_paid_amount), 0) as paid from {{ ref('fct_claim_lines') }}) as f
where p.paid <> f.paid
