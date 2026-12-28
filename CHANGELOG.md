# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-28

First release: steps 1 to 4 of the plan, the final README, the licence and the dynamic-vs-fixed metric.

### Added
- Metrics `avg_exchange_price_paid` and `dynamic_vs_fixed_exchange_price_gap` (dynamic minus fixed, sliced by household type), building block `day_ahead_cost`, and a reconciliation test of both against plain SQL per month, tariff and household type.
- Column `day_ahead_cost_eur` in `fct_monthly_bill`.
- License badge in the README.
- `LICENSE`: PolyForm Noncommercial License 1.0.0, and a licence section in the README.
- dlt pipeline `pipelines/smard_prices.py`: hourly DE-LU day-ahead prices from SMARD into `raw_smard.day_ahead_prices_hourly`.
- `scripts/generate_synthetic_data.py`: synthetic households, tariffs, contracts (with churn and re-signs) and hourly smart-meter consumption into `raw_synthetic.*`.
- 26 data-free pytest tests for both.
- README with data labelling, licensing caveat (SMARD wholesale-price licence under review, no price data committed) and the stated limits of the synthetic data.- dbt project in `dbt/` (dbt Core with dbt-duckdb, profile without secrets).
- Staging views `stg_day_ahead_prices`, `stg_smart_meter_readings`, `stg_households`, `stg_tariffs`, `stg_contracts`, each with its grain in the YAML description. Time series carry `hour_utc`, `hour_local` (Europe/Berlin) and `utc_offset_hours`.
- 40 dbt tests, including a DST-day test (23, 24 or 25 hours per local day) that fails for a fixed-offset conversion.
- Intermediate models: `int_hour_spine` (generated from the study-period variables), `int_public_holidays`, `int_meter_readings_with_contract`, `int_hourly_day_ahead_cost`.
- Marts: `dim_date`, `dim_hour`, `dim_household`, `dim_tariff`, `dim_contract`, `fct_hourly_price`, `fct_hourly_consumption`, `fct_monthly_bill`, each with its grain in the YAML description.
- 16 singular dbt tests (129 tests in total): no missing or duplicate price hours across DST, price bounds, no overlapping contracts, rolling average recomputed independently, bill reconciles to hourly readings.
- Semantic layer: semantic models `monthly_bill`, `contract`, `household`, `day_ahead_price` with `dim_date` as time spine, and metrics `active_contracts`, `revenue`, `avg_price_paid_per_kwh`, `avg_day_ahead_price`, `savings_from_shifting`, `avg_savings_per_dynamic_contract` (plus helpers `energy_consumed`, `billed_energy_cost`).
- `tests/test_metrics_reconcile.py` (every metric and month against plain SQL on the raw tables) and `tests/test_dbt_docs.py` (grain and descriptions everywhere).
- GitHub Actions CI (`.github/workflows/ci.yml`) and sqlfluff (`.sqlfluff`).
- `dbt-metricflow` and `sqlfluff` as dev dependencies.

### Changed
- `fct_hourly_price` has a Berlin `local_date` column, the time dimension of the semantic layer.
- All dbt SQL reformatted with sqlfluff (layout only, output unchanged).
- README rewritten: what the model says and does not say, model lineage graph, one metric (`avg_savings_per_dynamic_contract`) traced from source to report with a worked example, limitations.

### Fixed
- Descriptions of `savings_from_shifting` said it measured the benefit of shifting. It measures consumption timing against the month's average price, which is negative for most households that do not shift. Metric and column descriptions, and the README, now say so.
