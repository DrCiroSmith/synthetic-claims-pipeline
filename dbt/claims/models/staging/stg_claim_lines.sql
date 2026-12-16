/* One row per adjudication event. The extract can repeat a row, so the
   claim line key is deduplicated here; reversals keep their own key. */
with ranked as (
    select *,
           row_number() over (partition by trim(claim_line_key) order by _batch_id desc, _loaded_at desc) as rn
    from {{ source('bronze', 'claim_lines') }}
)
select
    trim(claim_line_key)                          as claim_line_key,
    trim(claim_id)                                as claim_id,
    trim(line_number)::int                        as line_number,
    trim(adjustment_seq)::int                     as adjustment_seq,
    nullif(trim(reverses_claim_line_key), '')     as reverses_claim_line_key,
    upper(trim(procedure_code))                   as procedure_code,
    nullif(upper(trim(modifier)), '')             as modifier,
    trim(units)::int                              as units,
    trim(billed_amount)::numeric(12, 2)           as billed_amount,
    trim(allowed_amount)::numeric(12, 2)          as allowed_amount,
    trim(paid_amount)::numeric(12, 2)             as paid_amount,
    upper(trim(line_status))                      as line_status,
    trim(adjudicated_date)::date                  as adjudicated_date,
    _batch_id                                     as batch_id
from ranked
where rn = 1
