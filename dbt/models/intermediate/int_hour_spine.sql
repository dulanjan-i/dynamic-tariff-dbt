-- One row per UTC hour of the study period, generated from the variables, NOT from the data.
-- Because it does not depend on what was loaded, tests can find hours that are missing.
with bounds as (
    select
        timezone('Europe/Berlin', cast('{{ var("study_start_local") }}' as timestamp)) as start_utc,
        timezone('Europe/Berlin', cast('{{ var("study_end_local") }}' as timestamp)) as end_utc
),

hours as (
    select unnest(generate_series(start_utc, end_utc - interval 1 hour, interval 1 hour)) as hour_utc
    from bounds
)

select
    hour_utc,
    {{ to_berlin_local('hour_utc') }}                          as hour_local,
    cast({{ to_berlin_local('hour_utc') }} as date)            as local_date,
    hour({{ to_berlin_local('hour_utc') }})                    as hour_of_day_local,
    {{ utc_offset_hours('hour_utc') }}                         as utc_offset_hours
from hours
