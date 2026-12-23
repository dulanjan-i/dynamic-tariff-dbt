-- One row per household per UTC hour, with the contract that was active on that Berlin calendar day.
-- LEFT join on purpose: a reading outside any contract keeps a null contract_id and fails a test
-- instead of silently disappearing. Overlapping contracts would duplicate rows and fail the grain test.
select
    m.household_id,
    m.hour_utc,
    cast(m.hour_local as date) as local_date,
    c.contract_id,
    c.tariff_id,
    m.consumption_kwh
from {{ ref('stg_smart_meter_readings') }} as m
left join {{ ref('stg_contracts') }} as c
    on
        m.household_id = c.household_id
        and cast(m.hour_local as date) >= c.contract_start_date
        and (c.contract_end_date is null or cast(m.hour_local as date) <= c.contract_end_date)
