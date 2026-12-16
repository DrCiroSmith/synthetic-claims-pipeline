/* Final state of each claim line for claims that passed validation. */
select
    n.claim_line_id,
    n.claim_id,
    n.line_number,
    c.member_id,
    c.provider_npi,
    c.plan_type,
    c.claim_type,
    c.place_of_service,
    c.primary_diagnosis,
    c.service_from_date,
    date_trunc('month', c.service_from_date)::date as service_month,
    n.procedure_code,
    n.units,
    n.final_line_status,
    n.was_reversed,
    n.adjudication_count,
    n.net_billed_amount,
    n.net_allowed_amount,
    n.net_paid_amount,
    n.last_adjudicated_date
from {{ ref('int_claim_lines_netted') }} as n
join {{ ref('int_claims_validated') }} as c using (claim_id)
where not c.is_quarantined
