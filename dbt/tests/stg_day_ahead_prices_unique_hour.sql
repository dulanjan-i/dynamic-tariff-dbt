-- Fails (returns rows) if a bidding zone has the same UTC hour twice.
select
    bidding_zone,
    hour_utc,
    count(*) as n
from {{ ref('stg_day_ahead_prices') }}
group by bidding_zone, hour_utc
having count(*) > 1
