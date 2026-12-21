# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- dlt pipeline `pipelines/smard_prices.py`: hourly DE-LU day-ahead prices from SMARD into `raw_smard.day_ahead_prices_hourly`.
- `scripts/generate_synthetic_data.py`: synthetic households, tariffs, contracts (with churn and re-signs) and hourly smart-meter consumption into `raw_synthetic.*`.
- 26 data-free pytest tests for both.
- README with data labelling, licensing caveat (SMARD wholesale-price licence under review, no price data committed) and the stated limits of the synthetic data.- dbt project in `dbt/` (dbt Core with dbt-duckdb, profile without secrets).
- Staging views `stg_day_ahead_prices`, `stg_smart_meter_readings`, `stg_households`, `stg_tariffs`, `stg_contracts`, each with its grain in the YAML description. Time series carry `hour_utc`, `hour_local` (Europe/Berlin) and `utc_offset_hours`.
- 40 dbt tests, including a DST-day test (23, 24 or 25 hours per local day) that fails for a fixed-offset conversion.
- Intermediate models: `int_hour_spine` (generated from the study-period variables), `int_public_holidays`, `int_meter_readings_with_contract`, `int_hourly_day_ahead_cost`.
- Marts: `dim_date`, `dim_hour`, `dim_household`, `dim_tariff`, `dim_contract`, `fct_hourly_price`, `fct_hourly_consumption`, `fct_monthly_bill`, each with its grain in the YAML description.
- 16 singular dbt tests (129 tests in total): no missing or duplicate price hours across DST, price bounds, no overlapping contracts, rolling average recomputed independently, bill reconciles to hourly readings.
