/* What the silver layer caught in each run. */
select 'quarantined_claims_' || lower(quarantine_reason) as check_name, count(*) as row_count
from {{ ref('int_claims_validated') }}
where is_quarantined
group by quarantine_reason
union all
select 'duplicate_claim_line_rows', count(*) - count(distinct trim(claim_line_key))
from {{ source('bronze', 'claim_lines') }}
union all
select 'reversed_claim_lines', count(*)
from {{ ref('int_claim_lines_netted') }}
where was_reversed
