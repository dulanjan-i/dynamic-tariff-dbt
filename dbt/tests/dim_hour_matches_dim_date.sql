-- Fails (returns rows) if dim_hour and dim_date disagree: every day must have as many hours as
-- hours_in_day says, and a repeated hour may only exist on a 25-hour day (exactly one there).
select
    d.date_day,
    d.hours_in_day,
    count(h.hour_utc)                          as hours_found,
    coalesce(sum(cast(h.is_repeated_hour as integer)), 0) as repeated_hours
from {{ ref('dim_date') }} as d
left join {{ ref('dim_hour') }} as h on h.local_date = d.date_day
group by d.date_day, d.hours_in_day
having count(h.hour_utc) <> d.hours_in_day
    or coalesce(sum(cast(h.is_repeated_hour as integer)), 0) <> case when d.hours_in_day = 25 then 1 else 0 end
