-- Fails (returns rows) if a price is outside the plausibility bounds (variables in dbt_project.yml).
-- Negative prices are normal and allowed; the bounds only catch unit or parsing errors.
select
    hour_utc,
    price_eur_per_mwh
from {{ ref('fct_hourly_price') }}
where
    price_eur_per_mwh < {{ var('price_min_eur_per_mwh') }}
    or price_eur_per_mwh > {{ var('price_max_eur_per_mwh') }}
