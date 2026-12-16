/* Every reversal line must point at an existing original line and carry
   exactly the negative of its paid amount. */
select r.claim_line_key
from {{ ref('stg_claim_lines') }} as r
left join {{ ref('stg_claim_lines') }} as o
  on o.claim_line_key = r.reverses_claim_line_key
where r.line_status = 'REVERSAL'
  and (o.claim_line_key is null or r.paid_amount <> -o.paid_amount)
