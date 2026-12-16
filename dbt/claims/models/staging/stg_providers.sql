with ranked as (
    select *,
           row_number() over (partition by trim(npi) order by _batch_id desc, _loaded_at desc) as rn
    from {{ source('bronze', 'providers') }}
)
select
    trim(npi)                     as npi,
    trim(provider_name)           as provider_name,
    trim(entity_type)::int        as entity_type,
    upper(trim(specialty))        as specialty,
    upper(trim(state))            as state,
    trim(zip_code)                as zip_code,
    {{ npi_is_valid('trim(npi)') }} as npi_is_valid,
    _batch_id                     as batch_id
from ranked
where rn = 1
