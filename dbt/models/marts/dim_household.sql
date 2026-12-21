select
    household_id,
    postcode_region,
    household_size,
    has_ev,
    has_heat_pump,
    has_battery,
    (has_ev or has_heat_pump) as has_flexible_load
from {{ ref('stg_households') }}
