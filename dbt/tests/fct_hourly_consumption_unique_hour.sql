-- Fails (returns rows) if a household has two readings for the same UTC hour. This also catches
-- overlapping contracts, which would duplicate readings when each is joined to its contract.
select
    household_id,
    hour_utc,
    count(*) as n
from {{ ref('fct_hourly_consumption') }}
group by household_id, hour_utc
having count(*) > 1
