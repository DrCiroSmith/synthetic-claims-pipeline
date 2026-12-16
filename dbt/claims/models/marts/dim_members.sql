select
    member_id, first_name, last_name, birth_date, sex, zip_code, plan_type,
    coverage_start, coverage_end
from {{ ref('stg_members') }}
