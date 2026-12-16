/* Net paid in gold must equal net paid in silver for every claim that
   passed validation. A non zero difference returns a row and fails. */
with silver as (
    select coalesce(sum(n.net_paid_amount), 0) as paid
    from {{ ref('int_claim_lines_netted') }} as n
    join {{ ref('int_claims_validated') }} as c using (claim_id)
    where not c.is_quarantined
),
gold as (
    select coalesce(sum(net_paid_amount), 0) as paid
    from {{ ref('fct_claim_lines') }}
)
select silver.paid as silver_paid, gold.paid as gold_paid
from silver cross join gold
where silver.paid <> gold.paid
