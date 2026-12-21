select
    tariff_id,
    tariff_type,
    tariff_name,
    tariff_type = 'dynamic' as is_dynamic,
    surcharge_ct_per_kwh,
    flat_price_ct_per_kwh,
    monthly_base_fee_eur
from {{ ref('stg_tariffs') }}
