select
    npi, provider_name,
    case entity_type when 1 then 'INDIVIDUAL' when 2 then 'ORGANIZATION' end as entity_type,
    specialty, state, zip_code
from {{ ref('stg_providers') }}
where npi_is_valid
