-- One row per household. SYNTHETIC.
select
    household_id,
    postcode_region,
    household_size,
    has_ev,
    has_heat_pump,
    has_battery
from {{ source('synthetic', 'households') }}
