-- One row per bidding zone per UTC hour. Renamed and typed; times made explicit in UTC and Berlin.
select
    bidding_zone,
    hour_utc,
    {{ to_berlin_local('hour_utc') }}  as hour_local,
    {{ utc_offset_hours('hour_utc') }} as utc_offset_hours,
    price_eur_per_mwh
from {{ source('smard', 'day_ahead_prices_hourly') }}
