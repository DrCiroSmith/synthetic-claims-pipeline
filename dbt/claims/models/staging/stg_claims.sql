with ranked as (
    select *,
           row_number() over (partition by trim(claim_id) order by _batch_id desc, _loaded_at desc) as rn
    from {{ source('bronze', 'claims') }}
)
select
    trim(claim_id)                    as claim_id,
    trim(member_id)                   as member_id,
    trim(provider_npi)                as provider_npi,
    upper(trim(claim_type))           as claim_type,
    trim(service_from_date)::date     as service_from_date,
    trim(service_to_date)::date       as service_to_date,
    trim(received_date)::date         as received_date,
    trim(place_of_service)            as place_of_service,
    upper(trim(primary_diagnosis))    as primary_diagnosis,
    _batch_id                         as batch_id
from ranked
where rn = 1
