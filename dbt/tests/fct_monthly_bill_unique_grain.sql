-- Fails (returns rows) if a contract has two bills for the same month.
select
    contract_id,
    month_start_date,
    count(*) as n
from {{ ref('fct_monthly_bill') }}
group by contract_id, month_start_date
having count(*) > 1
