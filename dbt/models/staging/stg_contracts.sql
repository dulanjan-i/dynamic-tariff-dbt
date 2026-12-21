-- One row per contract. end_date is null while the contract is still running. SYNTHETIC.
select
    contract_id,
    household_id,
    tariff_id,
    start_date as contract_start_date,
    end_date   as contract_end_date,
    monthly_base_fee_eur
from {{ source('synthetic', 'contracts') }}
