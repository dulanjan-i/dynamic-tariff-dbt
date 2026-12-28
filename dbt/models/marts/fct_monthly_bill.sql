-- One row per contract per Berlin calendar month in which the contract is active.
-- Built from a contract x month spine, so a contract-month without readings shows up as a gap
-- (null consumption) and fails a test, instead of silently missing.
with months as (
    select distinct
        month_start_date,
        month_end_date
    from {{ ref('dim_date') }}
),

contract_months as (
    select
        c.contract_id,
        c.household_id,
        c.tariff_id,
        c.tariff_type,
        c.monthly_base_fee_eur,
        m.month_start_date
    from {{ ref('dim_contract') }} as c
    inner join months as m
        on
            c.valid_from <= m.month_end_date
            and (c.valid_to is null or c.valid_to >= m.month_start_date)
),

consumption as (
    select
        contract_id,
        month_start_date,
        sum(consumption_kwh) as consumption_kwh,
        sum(day_ahead_cost_eur) as day_ahead_cost_eur
    from {{ ref('int_hourly_day_ahead_cost') }}
    group by contract_id, month_start_date
),

-- Simple (unweighted) average of the month's hourly day-ahead prices: the "market average".
market as (
    select
        cast(date_trunc('month', cast(hour_local as date)) as date) as month_start_date,
        avg(price_eur_per_mwh) as avg_day_ahead_price_eur_per_mwh
    from {{ ref('stg_day_ahead_prices') }}
    where bidding_zone = '{{ var("bidding_zone") }}'
    group by cast(date_trunc('month', cast(hour_local as date)) as date)
),

joined as (
    select
        cm.contract_id,
        cm.household_id,
        cm.tariff_id,
        cm.tariff_type,
        cm.month_start_date,
        cm.monthly_base_fee_eur,
        t.surcharge_ct_per_kwh,
        t.flat_price_ct_per_kwh,
        co.consumption_kwh,
        co.day_ahead_cost_eur,
        mk.avg_day_ahead_price_eur_per_mwh
    from contract_months as cm
    inner join {{ ref('dim_tariff') }} as t on cm.tariff_id = t.tariff_id
    left join consumption as co
        on cm.contract_id = co.contract_id and cm.month_start_date = co.month_start_date
    left join market as mk on cm.month_start_date = mk.month_start_date
)

select
    contract_id,
    household_id,
    tariff_id,
    month_start_date,
    consumption_kwh,
    -- The consumption priced at the hourly day-ahead price, for every contract (no surcharge).
    day_ahead_cost_eur,
    -- kWh-weighted day-ahead price of what this contract actually consumed.
    day_ahead_cost_eur * 1000.0 / nullif(consumption_kwh, 0) as avg_day_ahead_price_paid_eur_per_mwh,
    avg_day_ahead_price_eur_per_mwh,
    -- What the customer is billed for energy: dynamic = day-ahead cost + surcharge, fixed = flat price.
    case
        when tariff_type = 'dynamic' then day_ahead_cost_eur + consumption_kwh * surcharge_ct_per_kwh / 100.0
        else consumption_kwh * flat_price_ct_per_kwh / 100.0
    end as billed_energy_cost_eur,
    -- Dynamic contracts only: cost if the same kWh had been bought at the month's average price.
    case
        when tariff_type = 'dynamic'
            then
                consumption_kwh * (avg_day_ahead_price_eur_per_mwh / 1000.0 + surcharge_ct_per_kwh / 100.0)
    end as energy_cost_at_avg_price_eur,
    -- Dynamic contracts only: energy_cost_at_avg_price_eur - billed_energy_cost_eur. Positive when the
    -- household consumed in hours cheaper than the monthly average. The surcharge cancels out.
    case
        when tariff_type = 'dynamic'
            then
                consumption_kwh * avg_day_ahead_price_eur_per_mwh / 1000.0 - day_ahead_cost_eur
    end as savings_from_shifting_eur,
    monthly_base_fee_eur as base_fee_eur,
    case
        when tariff_type = 'dynamic' then day_ahead_cost_eur + consumption_kwh * surcharge_ct_per_kwh / 100.0
        else consumption_kwh * flat_price_ct_per_kwh / 100.0
    end + monthly_base_fee_eur as total_bill_eur
from joined
