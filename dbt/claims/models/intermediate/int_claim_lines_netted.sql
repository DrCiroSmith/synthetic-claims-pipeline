/* Collapse every adjudication event of a claim line (original, reversal,
   replacement) into its final state. Amounts are summed, so a reversed
   line nets to zero and a replaced line nets to the replacement. */
select
    claim_id || '-' || line_number                                       as claim_line_id,
    claim_id,
    line_number,
    count(*)                                                             as adjudication_count,
    max(adjustment_seq)                                                  as last_adjustment_seq,
    bool_or(line_status = 'REVERSAL')                                    as was_reversed,
    case (array_agg(line_status order by adjustment_seq desc))[1]
        when 'REVERSAL' then 'REVERSED' else (array_agg(line_status order by adjustment_seq desc))[1]
    end                                                                  as final_line_status,
    (array_agg(procedure_code order by adjustment_seq desc))[1]          as procedure_code,
    (array_agg(units order by adjustment_seq desc))[1]                   as units,
    sum(billed_amount)                                                   as net_billed_amount,
    sum(allowed_amount)                                                  as net_allowed_amount,
    sum(paid_amount)                                                     as net_paid_amount,
    max(adjudicated_date)                                                as last_adjudicated_date
from {{ ref('stg_claim_lines') }}
group by claim_id, line_number
