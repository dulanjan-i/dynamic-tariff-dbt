-- Fails (returns rows) if the rolling 7-day average is wrong. Recomputed with a time-range self-join
-- instead of a window function. Null is expected exactly while fewer than 7 days of history exist.
with recomputed as (
    select
        f.hour_utc,
        f.rolling_7d_avg_price_eur_per_mwh as actual,
        count(*) as hours_in_window,
        avg(g.price_eur_per_mwh) as expected
    from {{ ref('fct_hourly_price') }} as f
    inner join {{ ref('fct_hourly_price') }} as g
        on
            f.bidding_zone = g.bidding_zone
            and f.hour_utc >= g.hour_utc
            and g.hour_utc > f.hour_utc - interval 168 hour
    group by f.hour_utc, f.rolling_7d_avg_price_eur_per_mwh
)

select
    hour_utc,
    actual,
    expected,
    hours_in_window
from recomputed
where
    (hours_in_window < 168 and actual is not null)
    or (hours_in_window = 168 and (actual is null or abs(actual - expected) > 1e-6))
