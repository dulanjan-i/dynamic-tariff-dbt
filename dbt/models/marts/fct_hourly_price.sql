select
    bidding_zone,
    hour_utc,
    cast(hour_local as date) as local_date,
    price_eur_per_mwh,
    price_eur_per_mwh / 10.0 as price_ct_per_kwh,
    -- Rolling 7-day average: the 168 hours up to and including this one. Null until 168 hours exist.
    -- 168 rows equal 7 days only because the series has no gaps, which a test checks.
    case when count(*) over w = 168 then avg(price_eur_per_mwh) over w end as rolling_7d_avg_price_eur_per_mwh
from {{ ref('stg_day_ahead_prices') }}
window w as (
    partition by bidding_zone
    order by hour_utc
    rows between 167 preceding and current row
)
