/* Reloading the same extract as a new batch is not duplication. The
   duplicate count must describe one batch, never the sum of reloads. */
with biggest_batch as (
    select max(n) as n
    from (select count(*) as n from {{ source('bronze', 'claim_lines') }} group by _batch_id) as b
)
select r.row_count
from {{ ref('rpt_data_quality') }} as r
cross join biggest_batch
where r.check_name = 'duplicate_claim_line_rows'
  and r.row_count >= biggest_batch.n
