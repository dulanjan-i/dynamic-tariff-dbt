-- Fails (returns rows) if the "dynamic only" columns are filled for fixed contracts, empty for dynamic
-- ones, or if savings_from_shifting_eur is not energy_cost_at_avg_price_eur - billed_energy_cost_eur.
select
    b.contract_id,
    b.month_start_date,
    c.tariff_type,
    b.energy_cost_at_avg_price_eur,
    b.savings_from_shifting_eur,
    b.billed_energy_cost_eur
from {{ ref('fct_monthly_bill') }} as b
inner join {{ ref('dim_contract') }} as c on b.contract_id = c.contract_id
where (
    c.tariff_type = 'fixed'
    and (b.energy_cost_at_avg_price_eur is not null or b.savings_from_shifting_eur is not null)
)
or (
    c.tariff_type = 'dynamic'
    and (
        b.energy_cost_at_avg_price_eur is null
        or b.savings_from_shifting_eur is null
        or abs(b.savings_from_shifting_eur - (b.energy_cost_at_avg_price_eur - b.billed_energy_cost_eur)) > 1e-6
    )
)
