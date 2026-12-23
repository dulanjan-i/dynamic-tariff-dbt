-- Fails (returns rows) if hour_local, utc_offset_hours and hour_utc disagree. Local time minus the
-- offset must give back the UTC wall-clock time. This is what keeps the repeated autumn hour apart.
select
    'prices' as source_model,
    hour_utc
from {{ ref('stg_day_ahead_prices') }}
where hour_local - to_hours(utc_offset_hours) <> cast(timezone('UTC', hour_utc) as timestamp)
union all
select
    'meter' as source_model,
    hour_utc
from {{ ref('stg_smart_meter_readings') }}
where hour_local - to_hours(utc_offset_hours) <> cast(timezone('UTC', hour_utc) as timestamp)
