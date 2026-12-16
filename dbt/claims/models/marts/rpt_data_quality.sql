/* What the silver layer caught. Duplicates are counted inside the latest
   batch only, so reloading the same extract is not reported as duplication. */
with latest_batch as (
    select max(_batch_id) as batch_id from {{ source('bronze', 'claim_lines') }}
)
select 'quarantined_claims_' || lower(quarantine_reason) as check_name, count(*) as row_count
from {{ ref('int_claims_validated') }}
where is_quarantined
group by quarantine_reason
union all
select 'duplicate_claim_line_rows', count(*) - count(distinct trim(l.claim_line_key))
from {{ source('bronze', 'claim_lines') }} as l
join latest_batch on l._batch_id = latest_batch.batch_id
union all
select 'reversed_claim_lines', count(*)
from {{ ref('int_claim_lines_netted') }}
where was_reversed
