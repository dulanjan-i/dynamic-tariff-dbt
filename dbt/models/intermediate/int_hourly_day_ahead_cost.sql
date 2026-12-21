-- One row per household per UTC hour: what the exchange component of that hour's consumption cost.
-- day_ahead_cost_eur = kWh x day-ahead price. It is computed for every contract, fixed or dynamic,
-- because it measures WHEN the household consumed relative to the market, whatever it is billed.
select
    r.household_id,
    r.hour_utc,
    r.contract_id,
    r.tariff_id,
    cast(date_trunc('month', r.local_date) as date)  as month_start_date,
    r.consumption_kwh,
    p.price_eur_per_mwh                              as day_ahead_price_eur_per_mwh,
    r.consumption_kwh * p.price_eur_per_mwh / 1000.0 as day_ahead_cost_eur
from {{ ref('int_meter_readings_with_contract') }} as r
left join {{ ref('stg_day_ahead_prices') }} as p
    on  p.hour_utc = r.hour_utc
    and p.bidding_zone = '{{ var("bidding_zone") }}'
