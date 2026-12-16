select
    p.npi,
    p.provider_name,
    p.specialty,
    count(distinct f.claim_id)                                         as claims,
    count(*)                                                           as claim_lines,
    sum(f.net_paid_amount)                                             as paid_amount,
    round(sum(f.net_paid_amount) / nullif(count(distinct f.claim_id), 0), 2) as paid_per_claim
from {{ ref('fct_claim_lines') }} as f
join {{ ref('dim_providers') }} as p on p.npi = f.provider_npi
group by p.npi, p.provider_name, p.specialty
