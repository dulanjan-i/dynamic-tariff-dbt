# dynamic-tariff-dbt

A dbt project on a dynamic electricity tariff, built as a portfolio project. A fictional supplier sells
a dynamic tariff (day-ahead exchange price plus a surcharge) next to a fixed-price tariff and wants to
know two things:

1. How much do customers save by moving consumption into cheap exchange hours?
2. How many active contracts does it have each month?

The prices are **real**. The households, contracts and meter readings are **synthetic**. The goal is a
star schema with documented grains, tests and semantic-layer metrics, so that one metric can be traced
from the raw source to the report.

> **Status: step 1 of the plan (ingestion and synthetic data) only.** There is no dbt project yet. Nothing
> below the "What exists today" section is built, and no savings or revenue figure has been computed.

## What exists today

| Step | Status |
|---|---|
| 1. dlt pipeline for SMARD prices, synthetic data generator, tests | done (this repo) |
| 2. dbt project, staging models with explicit UTC / Europe/Berlin handling | not started |
| 3. Dimensions and facts with documented grain, dbt tests | not started |
| 4. Semantic models and metrics, docs, CI | not started |
| Stretch (Dagster, Metabase, BigQuery) | not planned yet |

## Data and licensing

| Data | Real or synthetic | Where it lives | Source |
|---|---|---|---|
| Hourly day-ahead price, bidding zone DE-LU, EUR/MWh | **Real** | `raw_smard.day_ahead_prices_hourly` | Bundesnetzagentur \| SMARD.de |
| Households, tariffs, contracts, smart-meter kWh | **Synthetic** | `raw_synthetic.*` (every table has a `SYNTHETIC DATA` comment) | `scripts/generate_synthetic_data.py` |

**Attribution:** Bundesnetzagentur | SMARD.de. SMARD publishes its market data under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and asks for exactly this attribution
(see [smard.de/home/datennutzung](https://www.smard.de/home/datennutzung), read on 2026-12-21).

**Caveat:** that same page says the licensing of the *wholesale prices* is currently being reviewed by the
Bundesnetzagentur (proceeding "HEDWIG"). For that reason **this repository does not contain any price
data**. `data/` is git-ignored and the pipeline downloads the prices when you run it. Re-check the terms
before redistributing any price series, any extract of it or any result derived from it.

No real customer data is used anywhere.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

python -m pipelines.smard_prices            # real prices, 2024-01-01 .. 2025-12-31 (Europe/Berlin)
python -m scripts.generate_synthetic_data   # synthetic households, contracts, consumption
pytest                                      # 26 tests, no network needed
```

Both commands write to `data/warehouse.duckdb`. The price pipeline is idempotent (dlt `merge` on
`bidding_zone, hour_utc`); the generator drops and recreates its own tables and is deterministic for a
given `--seed` (default 42).

The generator needs the prices first, because dynamic-tariff customers react to them.

## Time handling

* `hour_utc` is the instant SMARD publishes (UTC epoch milliseconds), unchanged.
* The study period is given as **Europe/Berlin calendar dates**, end exclusive. The default
  `2024-01-01 .. 2026-01-01` is 2023-12-31T23:00Z to 2025-12-31T23:00Z, so every local month is complete.
  That is 17,544 hourly prices (leap year 2024 plus 2025). The run on 2026-12-21 loaded all of them,
  none missing.
* Local days on DST changes have 23 or 25 hours (2024-03-31, 2024-10-27, 2025-03-30, 2025-10-26). The
  generator works on the UTC hour axis and derives local time from it, never the other way round, and
  the tests cover the 23-hour and 25-hour days. The dbt staging models (step 2) will carry both
  `hour_utc` and `hour_local`.
* **Resolution change:** the day-ahead market moved to 15-minute products on 2025-10-01. SMARD still
  serves an hourly series. For two sample weeks (one before, one after the change) I compared it with
  SMARD's 15-minute series: the hourly value equals the mean of the four quarter-hours (maximum
  difference 0.005 EUR/MWh, i.e. rounding). That is an observation on those weeks, not a documented
  guarantee from SMARD.

## The synthetic data

All assumptions are named fields of `Assumptions` in
[`scripts/generate_synthetic_data.py`](scripts/generate_synthetic_data.py), which is the authoritative
list. They were fixed before any result was looked at. They are illustrative round numbers, not
estimates of real customers or of any real supplier's tariff. **They must not be tuned to make results
look better.**

| Table | Grain |
|---|---|
| `households` | one row per household (500): postcode region, size, `has_ev`, `has_heat_pump`, `has_battery` |
| `tariffs` | one row per tariff: dynamic (day-ahead price + surcharge) and fixed (flat price) |
| `contracts` | one row per contract: household, tariff, start and end date, monthly base fee. Includes churn and re-signs; contracts of one household never overlap |
| `smart_meter_hourly` | one row per household per UTC hour, **only while a contract is active** |

How consumption is built:

* **Base load** by household size, with an hourly profile (weekday and weekend), a mild winter peak and
  random noise.
* **Electric vehicle** (home charging, 18:00 to 07:00 local): on 55% of nights the car needs about 12 kWh
  at up to 7.4 kW. Without price reaction it charges from plug-in time. With the dynamic tariff it fills
  the cheapest hours of the night first.
* **Heat pump:** a daily energy demand following a seasonal curve (not weather). Without price reaction
  it follows a fixed daily profile. With the dynamic tariff it runs in the cheaper half of the day.
* **Price reaction:** dynamic-tariff customers move `shift_share` (70%) of the flexible kWh (EV and heat
  pump) into the cheap hours of that window. The remaining 30% and all base load ignore prices.
* The meter table stores only total kWh, like a real meter. The components are not stored.

Consequences you should keep in mind when reading any later result:

* **Savings are a consequence of the assumptions.** Because the generator moves dynamic customers' load
  into cheap hours, "dynamic customers pay a lower average price per kWh" is built in. Later metrics
  show that the model works as designed. They do not show that real customers would save that much.
* No self-selection: the tariff is drawn independently of household attributes (50/50).
* Contracts start on the 1st and end on the last day of a month.
* `has_battery` is stored but does not affect consumption in this version.
* The first and last partial EV charging nights of the study period are not simulated, and energy that
  falls outside a contract is dropped.
* Postcode regions are random two-digit codes, not real geography.

With seed 42 and the pinned dependencies, the generator produces 500 households, 544 contracts (280
dynamic, 264 fixed) and about 6.0 million meter rows. Two runs produce identical content.

## Tests

`pytest` runs 26 data-free tests: loader parsing and chunk selection, a pipeline run against a faked
SMARD (including idempotency and the missing-hour warning), contract rules (month boundaries, no
overlap, churn and re-signs), reproducibility, energy conservation when load is shifted, shifting into
the cheapest hours, DST days, and an end-to-end write to DuckDB. There is no CI workflow yet; that is
part of a later step.

## How this was built

With Claude Code, one step at a time: each step is a pull request that the author reviews before the next
one starts. Commits are authored by the repository owner with Claude as a co-author.
