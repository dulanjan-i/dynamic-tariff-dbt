# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- dlt pipeline `pipelines/smard_prices.py`: hourly DE-LU day-ahead prices from SMARD into `raw_smard.day_ahead_prices_hourly`.
- `scripts/generate_synthetic_data.py`: synthetic households, tariffs, contracts (with churn and re-signs) and hourly smart-meter consumption into `raw_synthetic.*`.
- 26 data-free pytest tests for both.
- README with data labelling, licensing caveat (SMARD wholesale-price licence under review, no price data committed) and the stated limits of the synthetic data.
