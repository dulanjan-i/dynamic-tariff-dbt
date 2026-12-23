-- Fails (returns rows) if a local day has the wrong number of hours. EU rule: clocks change on the
-- last Sunday of March (day has 23 hours) and of October (25 hours); every other day has 24.
-- The first and last local day of the loaded range are skipped, in case the range cuts them short.
with day_counts as (
    select
        cast(hour_local as date) as local_date,
        count(*) as hours
    from {{ ref('stg_day_ahead_prices') }}
    group by 1
),

bounds as (
    select
        min(local_date) as first_day,
        max(local_date) as last_day
    from day_counts
),

checked as (
    select
        dc.local_date,
        dc.hours,
        case
            when
                dc.local_date = make_date(year(dc.local_date), 3, 31)
                - cast(dayofweek(make_date(year(dc.local_date), 3, 31)) as integer) then 23
            when
                dc.local_date = make_date(year(dc.local_date), 10, 31)
                - cast(dayofweek(make_date(year(dc.local_date), 10, 31)) as integer) then 25
            else 24
        end as expected_hours
    from day_counts as dc
    cross join bounds as b
    where dc.local_date > b.first_day and dc.local_date < b.last_day
)

select
    local_date,
    hours,
    expected_hours
from checked
where hours <> expected_hours
