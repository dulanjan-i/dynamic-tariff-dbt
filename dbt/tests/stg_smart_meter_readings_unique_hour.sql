-- Fails (returns rows) if a household has two readings for the same UTC hour.
select
    household_id,
    hour_utc,
    count(*) as n
from {{ ref('stg_smart_meter_readings') }}
group by household_id, hour_utc
having count(*) > 1
