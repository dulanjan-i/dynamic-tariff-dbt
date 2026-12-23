-- Fails (returns rows) if two contracts of one household overlap in time. valid_to is inclusive,
-- null means still running.
select
    a.household_id,
    a.contract_id as contract_a,
    b.contract_id as contract_b
from {{ ref('dim_contract') }} as a
inner join {{ ref('dim_contract') }} as b
    on
        a.household_id = b.household_id
        and a.contract_id < b.contract_id
        and a.valid_from <= coalesce(b.valid_to, date '9999-12-31')
        and b.valid_from <= coalesce(a.valid_to, date '9999-12-31')
