select
    c.contract_id,
    c.household_id,
    c.tariff_id,
    t.tariff_type,
    c.contract_start_date                                                   as valid_from,
    c.contract_end_date                                                     as valid_to,
    c.contract_end_date is null                                             as is_open_ended,
    c.monthly_base_fee_eur,
    -- 1 for the household's first contract, 2 after a re-sign, and so on.
    row_number() over (partition by c.household_id order by c.contract_start_date)      as contract_sequence_number,
    row_number() over (partition by c.household_id order by c.contract_start_date desc) = 1 as is_latest_contract
from {{ ref('stg_contracts') }} as c
inner join {{ ref('stg_tariffs') }} as t on t.tariff_id = c.tariff_id
