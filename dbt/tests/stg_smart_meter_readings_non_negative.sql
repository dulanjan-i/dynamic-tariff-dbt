-- Fails (returns rows) if any consumption is negative.
select
    household_id,
    hour_utc,
    consumption_kwh
from {{ ref('stg_smart_meter_readings') }}
where consumption_kwh < 0
