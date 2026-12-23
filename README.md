# dynamic-tariff-dbt

A dbt project on a dynamic electricity tariff, built as a portfolio project. A fictional supplier sells
a dynamic tariff (day-ahead exchange price plus a surcharge) next to a fixed-price tariff and wants to
know two things:

1. How much do customers save by moving consumption into cheap exchange hours?
2. How many active contracts does it have each month?

The prices are **real**. The households, contracts and meter readings are **synthetic**. The goal is a
star schema with documented grains, tests and semantic-layer metrics, so that one metric can be traced
from the raw source to the report.

> **Status: steps 1 to 4 of the plan (ingestion, synthetic data, staging, dimensions and facts, semantic
> layer, CI).** Still to do: the final README (metric trace from source to report) and the v0.1.0 tag.
> No headline figure is reported here: savings follow from the synthetic assumptions, see "The synthetic data".

## What exists today

| Step | Status |
|---|---|
| 1. dlt pipeline for SMARD prices, synthetic data generator, tests | done (this repo) |
| 2. dbt project, staging models with explicit UTC / Europe/Berlin handling | done |
| 3. Dimensions and facts with documented grain, dbt tests | done |
| 4. Semantic models and metrics, docs, CI, sqlfluff | done |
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
pytest                                      # 31 tests; 29 run on a bare checkout, 2 need the steps below

cd dbt
dbt build                                   # 17 models, 131 tests
dbt docs generate --static                  # docs with lineage graph: dbt/target/static_index.html
mf query --metrics active_contracts,revenue --group-by metric_time__month --limit 3
cd .. && pytest                             # now all 31, incl. every metric checked against raw SQL
sqlfluff lint dbt/models dbt/macros dbt/tests
```

Both commands write to `data/warehouse.duckdb`. The price pipeline is idempotent (dlt `merge` on
`bidding_zone, hour_utc`); the generator drops and recreates its own tables and is deterministic for a
given `--seed` (default 42).

The generator needs the prices first, because dynamic-tariff customers react to them. dbt reads both
(`raw_smard`, `raw_synthetic`) and writes the staging views to the schema `staging` in the same file.
Run dbt from inside `dbt/`: the profile ([`dbt/profiles.yml`](dbt/profiles.yml)) has no secrets.

## The dbt model

```
raw_smard / raw_synthetic          (sources, loaded by dlt and the generator)
        |
   staging/        stg_*           one model per source: renamed, typed, UTC + Berlin time
        |
   intermediate/   int_*           joins and spines that are not a business entity
        |
   marts/          dim_*, fct_*    star schema for analysis
```

Staging cleans one source at a time. Intermediate holds logic that several marts share (the hour
spine, readings matched to their contract, hourly exchange cost) without exposing it as a table
analysts should query. Marts are the star schema. Staging and intermediate are views, marts are tables.

| Model | Kind | Grain (one row per ...) |
|---|---|---|
| `dim_date` | dimension | Berlin calendar day (weekday, nationwide public holiday, hours in day, DST-change flag) |
| `dim_hour` | dimension | UTC hour (local time, UTC offset, summer-time flag, repeated-hour flag) |
| `dim_household` | dimension | household |
| `dim_tariff` | dimension | tariff |
| `dim_contract` | dimension | contract, with `valid_from` / `valid_to` and the household's contract sequence number |
| `fct_hourly_price` | fact | bidding zone and UTC hour (price, rolling 7-day average) |
| `fct_hourly_consumption` | fact | household and UTC hour, only while a contract is active |
| `fct_monthly_bill` | fact | contract and Berlin calendar month in which it is active |

The grain of every model is also the first sentence of its YAML description.

**Bill columns.** For every contract: kWh, the kWh-weighted day-ahead price actually paid (exchange
component only), the simple monthly average day-ahead price, the billed energy cost (dynamic: exchange
cost plus surcharge, fixed: kWh times the flat price), the base fee and the total. For dynamic contracts
only: `energy_cost_at_avg_price_eur` (the same kWh at the month's average price) and
`savings_from_shifting_eur` (that minus the billed cost). Savings are signed: a household that consumes in
expensive hours has negative savings. Both prices and the surcharge are before VAT.

**Window functions used:** a rolling 7-day average price (`fct_hourly_price`), `ROW_NUMBER` for the
contract sequence and latest contract (`dim_contract`), and `ROW_NUMBER` to flag the repeated autumn hour
(`dim_hour`).

**Study period** is set once in `dbt/dbt_project.yml` (`study_start_local`, `study_end_local`) and must
match what the SMARD pipeline loaded. The hour spine is generated from these variables, not from the
data, so a missing price hour is a test failure and not a silent gap.

## The semantic layer

Four semantic models ([`dbt/models/semantic/`](dbt/models/semantic/_semantic_models.yml)) sit on the
marts: `monthly_bill` (the measures), `contract` and `household` (to slice by tariff type or household
attributes) and `day_ahead_price`. `dim_date` is the time spine. The time dimension is the **Berlin
calendar** (`month_start_date` on bills, `local_date` on prices). Bucketing the UTC timestamps would put
the hours around midnight into the wrong month and the two sides would disagree.

| Metric | Definition |
|---|---|
| `active_contracts` | distinct contracts with a bill row in the month, i.e. active in that month |
| `revenue` | billed energy plus base fees, EUR, no VAT |
| `avg_price_paid_per_kwh` | billed energy cost divided by kWh, EUR/kWh. For dynamic contracts this includes the surcharge, and across both tariffs it mixes tariff types, so group by `contract__tariff_type` |
| `avg_day_ahead_price` | simple average of the hourly DE-LU day-ahead prices, EUR/kWh |
| `savings_from_shifting` | dynamic contracts only: cost at the month's average price minus billed cost, EUR. Signed |
| `avg_savings_per_dynamic_contract` | `savings_from_shifting` divided by the dynamic contracts active in the month |
| `energy_consumed`, `billed_energy_cost` | building blocks of the ratio metrics |

`churn_rate` (a stretch goal in the plan) is not built.

**Checked against raw SQL.** [`tests/test_metrics_reconcile.py`](tests/test_metrics_reconcile.py) recomputes
every metric for every month directly from the raw tables, without any dbt model, and compares it with
what `mf query` returns. I confirmed that it fails when a metric is wrongly defined (revenue without base
fees, a denominator without the dynamic filter).

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every pull request and on pushes to `main`:

1. **sqlfluff and data-free pytest** (no warehouse; the docs tests only parse the project).
2. **dbt build and metric reconciliation:** downloads the SMARD prices, generates the synthetic data, runs
   `dbt build`, `dbt docs generate --static`, then the full pytest suite, and uploads the docs site
   (`dbt-docs` artifact, no data inside).

The prices are downloaded at run time and never stored, because of the licence caveat above. Linting uses
sqlfluff's DuckDB dialect and its jinja templater with this project's macros ([`.sqlfluff`](.sqlfluff));
`ST06` (column reordering) is switched off because the column order of the marts is deliberate. Before
opening the pull request I replayed both jobs step by step in a fresh clone and virtualenv. The first run
on GitHub's runners is the one on that pull request.

## Time handling

* `hour_utc` is the instant SMARD publishes (UTC epoch milliseconds), unchanged.
* The study period is given as **Europe/Berlin calendar dates**, end exclusive. The default
  `2024-01-01 .. 2026-01-01` is 2023-12-31T23:00Z to 2025-12-31T23:00Z, so every local month is complete.
  That is 17,544 hourly prices (leap year 2024 plus 2025). The run on 2026-12-21 loaded all of them,
  none missing.
* Local days on DST changes have 23 or 25 hours (2024-03-31, 2024-10-27, 2025-03-30, 2025-10-26). The
  generator works on the UTC hour axis and derives local time from it, never the other way round, and
  the tests cover the 23-hour and 25-hour days.
* **Staging layer:** every staged time series carries `hour_utc` (the key), `hour_local` (Europe/Berlin
  wall-clock time) and `utc_offset_hours` (1 or 2). The local time alone is not unique, because the hour
  02:00 to 03:00 happens twice when clocks go back, so the offset keeps the two apart. The conversion
  lives in one place, [`dbt/macros/time.sql`](dbt/macros/time.sql). Billing by local day or month needs
  exactly this: a local day has 23, 24 or 25 hours.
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

**dbt** (`cd dbt && dbt build`): 131 tests on 17 models. Generic tests (not-null, unique,
accepted-values, relationships) on every model, and 16 singular tests: unique hours, non-negative
consumption and price bounds, no overlapping contracts, no missing or duplicate price hours across DST,
the rolling average recomputed by a self-join, holidays against dates checked by hand, and the bill
reconciled to the hourly readings and to its own savings formula. I broke the code on purpose in five
ways (a missing price hour, a 167-hour window, flipped savings, overlapping contracts, contracts
matched on the UTC date) and each was caught. Not every test was checked this way. Two of them guard
the DST handling: the three time columns must agree with each other, and every local
day must have 24 hours except the last Sundays of March (23) and October (25). I checked that the second
one fails if Berlin time is replaced by a fixed UTC+1 or UTC+2 offset. The first one alone did not catch
that, which is why both exist.

**Python:** `pytest` runs 31 tests, 29 of them data-free (the other 2 skip until a warehouse and a docs
catalog exist). Two are the metric reconciliation above and a documentation check: every model states its
grain, every model, column, semantic model and metric has a description, and every real column is
documented. The rest: loader parsing and chunk selection, a pipeline run against a faked
SMARD (including idempotency and the missing-hour warning), contract rules (month boundaries, no
overlap, churn and re-signs), reproducibility, energy conservation when load is shifted, shifting into
the cheapest hours, DST days, and an end-to-end write to DuckDB.

## How this was built

With Claude Code, one step at a time: each step is a pull request that the author reviews before the next
one starts. Commits are authored by the repository owner with Claude as a co-author.
