-- Fails (returns rows) if the price series has a missing, unexpected or duplicate hour.
-- The expected hours come from the spine (generated from the study period), not from the prices,
-- so this holds across both DST changes of each year: 23-hour and 25-hour days included.
select
    'missing_price' as problem,
    s.hour_utc
from {{ ref('int_hour_spine') }} as s
left join {{ ref('fct_hourly_price') }} as p
    on s.hour_utc = p.hour_utc and p.bidding_zone = '{{ var("bidding_zone") }}'
where p.hour_utc is null

union all

select
    'unexpected_hour' as problem,
    p.hour_utc
from {{ ref('fct_hourly_price') }} as p
left join {{ ref('int_hour_spine') }} as s on p.hour_utc = s.hour_utc
where s.hour_utc is null

union all

select
    'duplicate_hour' as problem,
    hour_utc
from {{ ref('fct_hourly_price') }}
group by bidding_zone, hour_utc
having count(*) > 1
