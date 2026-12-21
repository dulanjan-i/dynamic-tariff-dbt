-- One row per household per UTC hour (only while a contract is active). SYNTHETIC.
select
    household_id,
    hour_utc,
    {{ to_berlin_local('hour_utc') }}  as hour_local,
    {{ utc_offset_hours('hour_utc') }} as utc_offset_hours,
    kwh                                as consumption_kwh
from {{ source('synthetic', 'smart_meter_hourly') }}
