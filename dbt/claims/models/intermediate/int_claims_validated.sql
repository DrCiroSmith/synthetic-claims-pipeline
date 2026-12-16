/* Flag claims that cannot be trusted downstream instead of dropping them
   silently. Quarantined claims stay out of gold facts. */
select
    c.*,
    m.member_id is not null                    as member_found,
    p.npi is not null                          as provider_found,
    {{ npi_is_valid('c.provider_npi') }}       as npi_is_valid,
    m.plan_type,
    case
        when not {{ npi_is_valid('c.provider_npi') }} then 'INVALID_NPI'
        when p.npi is null then 'UNKNOWN_PROVIDER'
        when m.member_id is null then 'UNKNOWN_MEMBER'
    end                                        as quarantine_reason,
    (m.member_id is null or p.npi is null
        or not {{ npi_is_valid('c.provider_npi') }}) as is_quarantined
from {{ ref('stg_claims') }} as c
left join {{ ref('stg_members') }} as m on m.member_id = c.member_id
left join {{ ref('stg_providers') }} as p on p.npi = c.provider_npi
