with days as (
    select local_date as date_day, count(*) as hours_in_day
    from {{ ref('int_hour_spine') }}
    group by local_date
)

select
    d.date_day,
    year(d.date_day)                                  as year_number,
    month(d.date_day)                                 as month_number,
    cast(date_trunc('month', d.date_day) as date)     as month_start_date,
    last_day(d.date_day)                              as month_end_date,
    isodow(d.date_day)                                as day_of_week_iso,
    dayname(d.date_day)                               as day_name,
    isodow(d.date_day) >= 6                           as is_weekend,
    h.holiday_date is not null                        as is_public_holiday,
    h.holiday_name                                    as public_holiday_name,
    d.hours_in_day,
    d.hours_in_day <> 24                              as is_dst_change_day
from days as d
left join {{ ref('int_public_holidays') }} as h on h.holiday_date = d.date_day
