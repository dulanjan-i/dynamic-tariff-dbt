select
    household_id,
    hour_utc,
    contract_id,
    consumption_kwh
from {{ ref('int_meter_readings_with_contract') }}
