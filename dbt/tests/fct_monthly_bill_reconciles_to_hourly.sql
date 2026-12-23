-- Fails (returns rows) if monthly kWh differ from the sum of the hourly readings of the same
-- contract and month, or if kWh were lost or created overall.
with hourly as (
    select
        contract_id,
        cast(date_trunc('month', cast(timezone('Europe/Berlin', hour_utc) as date)) as date) as month_start_date,
        sum(consumption_kwh) as kwh
    from {{ ref('fct_hourly_consumption') }}
    group by 1, 2
)

select
    b.contract_id,
    b.month_start_date,
    b.consumption_kwh as monthly_kwh,
    h.kwh as hourly_kwh
from {{ ref('fct_monthly_bill') }} as b
full outer join hourly as h
    on b.contract_id = h.contract_id and b.month_start_date = h.month_start_date
where abs(coalesce(b.consumption_kwh, 0) - coalesce(h.kwh, 0)) > 1e-6
