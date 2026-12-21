select
    hour_utc,
    hour_local,
    local_date,
    hour_of_day_local,
    utc_offset_hours,
    utc_offset_hours = 2 as is_summer_time,
    -- The second pass through the same wall-clock time on the autumn DST change.
    row_number() over (partition by hour_local order by hour_utc) = 2 as is_repeated_hour
from {{ ref('int_hour_spine') }}
