/* Flag claims that cannot be trusted downstream instead of dropping them
   silently. Quarantined claims stay out of gold facts. */
with checked as (
    select
        c.*,
        m.plan_type,
        m.member_id is not null                    as member_found,
        p.npi is not null                          as provider_found,
        {{ npi_is_valid('c.provider_npi') }}       as npi_is_valid,
        (m.member_id is not null
            and c.service_from_date between m.coverage_start
                and coalesce(m.coverage_end, '9999-12-31'::date)) as within_coverage
    from {{ ref('stg_claims') }} as c
    left join {{ ref('stg_members') }} as m on m.member_id = c.member_id
    left join {{ ref('stg_providers') }} as p on p.npi = c.provider_npi
)
select
    *,
    case
        when not npi_is_valid then 'INVALID_NPI'
        when not provider_found then 'UNKNOWN_PROVIDER'
        when not member_found then 'UNKNOWN_MEMBER'
        when not within_coverage then 'OUTSIDE_COVERAGE'
    end as quarantine_reason,
    not (npi_is_valid and provider_found and member_found and within_coverage) as is_quarantined
from checked
