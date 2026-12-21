-- One row per tariff. SYNTHETIC.
select
    tariff_id,
    tariff_type,
    tariff_name,
    surcharge_ct_per_kwh,
    flat_price_ct_per_kwh,
    monthly_base_fee_eur
from {{ source('synthetic', 'tariffs') }}
