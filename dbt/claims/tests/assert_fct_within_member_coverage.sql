/* Gold facts may only hold services the member was covered for. */
select f.claim_line_id
from {{ ref('fct_claim_lines') }} as f
join {{ ref('dim_members') }} as m using (member_id)
where f.service_from_date < m.coverage_start
   or f.service_from_date > coalesce(m.coverage_end, '9999-12-31'::date)
