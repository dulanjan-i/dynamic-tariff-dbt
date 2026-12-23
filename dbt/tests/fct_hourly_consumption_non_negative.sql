-- Fails (returns rows) if any consumption is negative.
select
    household_id,
    hour_utc,
    consumption_kwh
from {{ ref('fct_hourly_consumption') }}
where consumption_kwh < 0
