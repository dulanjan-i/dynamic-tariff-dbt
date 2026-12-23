-- Nationwide German public holidays for every year of the study period.
-- Regional holidays (e.g. Epiphany, Corpus Christi, Reformation Day) are NOT included.
-- Easter Sunday by the Meeus/Jones/Butcher algorithm; the other movable holidays are offsets from it.
with years as (
    select distinct year(local_date) as y from {{ ref('int_hour_spine') }}
),

s1 as (
    select
        y,
        y % 19 as a,
        y // 100 as b,
        y % 100 as c
    from years
),

s2 as (
    select
        *,
        b // 4 as d,
        b % 4 as e,
        (b + 8) // 25 as f
    from s1
),

s3 as (
    select
        *,
        (b - f + 1) // 3 as g
    from s2
),

s4 as (
    select
        *,
        (19 * a + b - d - g + 15) % 30 as h,
        c // 4 as i,
        c % 4 as k
    from s3
),

s5 as (
    select
        *,
        (32 + 2 * e + 2 * i - h - k) % 7 as l
    from s4
),

s6 as (
    select
        *,
        (a + 11 * h + 22 * l) // 451 as m
    from s5
),

easter as (
    select
        y,
        make_date(y, (h + l - 7 * m + 114) // 31, ((h + l - 7 * m + 114) % 31) + 1) as easter_sunday
    from s6
),

holidays as (
    select
        make_date(y, 1, 1) as holiday_date,
        'New Year''s Day' as holiday_name
    from easter
    union all
    select
        easter_sunday - 2 as holiday_date,
        'Good Friday' as holiday_name
    from easter
    union all
    select
        easter_sunday + 1 as holiday_date,
        'Easter Monday' as holiday_name
    from easter
    union all
    select
        make_date(y, 5, 1) as holiday_date,
        'Labour Day' as holiday_name
    from easter
    union all
    select
        easter_sunday + 39 as holiday_date,
        'Ascension Day' as holiday_name
    from easter
    union all
    select
        easter_sunday + 50 as holiday_date,
        'Whit Monday' as holiday_name
    from easter
    union all
    select
        make_date(y, 10, 3) as holiday_date,
        'German Unity Day' as holiday_name
    from easter
    union all
    select
        make_date(y, 12, 25) as holiday_date,
        'Christmas Day' as holiday_name
    from easter
    union all
    select
        make_date(y, 12, 26) as holiday_date,
        'Second Day of Christmas' as holiday_name
    from easter
)

select
    holiday_date,
    holiday_name
from holidays
