/* Collapse every adjudication event of a claim line (original, reversal,
   replacement) into its final state. Amounts are summed, so a reversed
   line nets to zero and a replaced line nets to the replacement. */
with events as (
    select *,
           row_number() over (partition by claim_id, line_number order by adjustment_seq desc) as newest_first
    from {{ ref('stg_claim_lines') }}
)
select
    claim_id || '-' || line_number                                       as claim_line_id,
    claim_id,
    line_number,
    count(*)                                                             as adjudication_count,
    max(adjustment_seq)                                                  as last_adjustment_seq,
    max(case when line_status = 'REVERSAL' then 1 else 0 end) = 1        as was_reversed,
    max(case when newest_first = 1 then
        case line_status when 'REVERSAL' then 'REVERSED' else line_status end
    end)                                                                 as final_line_status,
    max(case when newest_first = 1 then procedure_code end)              as procedure_code,
    max(case when newest_first = 1 then units end)                       as units,
    sum(billed_amount)                                                   as net_billed_amount,
    sum(allowed_amount)                                                  as net_allowed_amount,
    sum(paid_amount)                                                     as net_paid_amount,
    max(adjudicated_date)                                                as last_adjudicated_date
from events
group by claim_id, line_number
