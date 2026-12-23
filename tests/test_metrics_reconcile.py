"""Check every metric, for every month, against plain SQL on the RAW tables.

The SQL below does not use any dbt model or the semantic layer, so a wrong metric definition,
a wrong join or a wrong time zone in the models cannot cancel out. Needs the built warehouse
(`python -m pipelines.smard_prices`, `python -m scripts.generate_synthetic_data`, `dbt build`)
and skips otherwise, so a plain `pytest` on a fresh checkout stays data-free.
"""

import csv
import shutil
import subprocess
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "warehouse.duckdb"
DBT_DIR = ROOT / "dbt"
MF = ROOT / ".venv" / "bin" / "mf"
MF = MF if MF.exists() else Path(shutil.which("mf") or "mf")  # a CI runner has no .venv

METRICS = [
    "active_contracts", "revenue", "energy_consumed", "billed_energy_cost", "avg_price_paid_per_kwh",
    "avg_day_ahead_price", "savings_from_shifting", "avg_savings_per_dynamic_contract",
]

RAW_SQL = """
with local_hours as (
    select m.household_id, m.kwh, p.price_eur_per_mwh as price,
           timezone('Europe/Berlin', m.hour_utc)::date as d
    from raw_synthetic.smart_meter_hourly m
    join raw_smard.day_ahead_prices_hourly p on p.hour_utc = m.hour_utc
),
months as (
    select distinct date_trunc('month', timezone('Europe/Berlin', hour_utc))::date as mon
    from raw_smard.day_ahead_prices_hourly
),
market as (
    select date_trunc('month', timezone('Europe/Berlin', hour_utc))::date as mon,
           avg(price_eur_per_mwh) as avg_price
    from raw_smard.day_ahead_prices_hourly group by 1
),
hours as (
    select date_trunc('month', h.d)::date as mon, c.contract_id, t.tariff_type,
           h.kwh, h.price, t.surcharge_ct_per_kwh, t.flat_price_ct_per_kwh, mk.avg_price
    from local_hours h
    join raw_synthetic.contracts c
      on c.household_id = h.household_id and h.d >= c.start_date and (c.end_date is null or h.d <= c.end_date)
    join raw_synthetic.tariffs t on t.tariff_id = c.tariff_id
    join market mk on mk.mon = date_trunc('month', h.d)::date
),
energy as (
    select mon,
           sum(kwh) as kwh,
           sum(case when tariff_type = 'dynamic' then kwh * (price / 1000.0 + surcharge_ct_per_kwh / 100.0)
                    else kwh * flat_price_ct_per_kwh / 100.0 end) as billed_energy,
           sum(case when tariff_type = 'dynamic' then kwh * avg_price / 1000.0 - kwh * price / 1000.0 end) as savings
    from hours group by mon
),
active as (
    select mo.mon,
           count(*) as contracts,
           count(*) filter (where t.tariff_type = 'dynamic') as dynamic_contracts,
           sum(c.monthly_base_fee_eur) as base_fees
    from months mo
    join raw_synthetic.contracts c
      on c.start_date <= last_day(mo.mon) and (c.end_date is null or c.end_date >= mo.mon)
    join raw_synthetic.tariffs t on t.tariff_id = c.tariff_id
    group by mo.mon
)
select a.mon, a.contracts, a.base_fees + e.billed_energy as revenue, e.kwh, e.billed_energy,
       e.billed_energy / e.kwh as price_paid, mk.avg_price / 1000.0 as avg_day_ahead,
       e.savings, e.savings / a.dynamic_contracts as savings_per_dynamic
from active a join energy e using (mon) join market mk using (mon)
order by a.mon
"""


def mf_query(tmp_path):
    out = tmp_path / "metrics.csv"
    args = [str(MF), "query", "--metrics", ",".join(METRICS), "--group-by", "metric_time__month",
            "--order", "metric_time__month", "--csv", str(out)]
    subprocess.run(args, cwd=DBT_DIR, check=True, capture_output=True, text=True)
    with open(out) as f:
        return {row["metric_time__month"][:10]: row for row in csv.DictReader(f)}


@pytest.mark.skipif(not (DB.exists() and shutil.which(str(MF)) and (DBT_DIR / "target" / "semantic_manifest.json").exists()),
                    reason="needs the built warehouse, mf and a parsed dbt project")
def test_every_metric_matches_plain_sql_on_the_raw_tables(tmp_path):
    con = duckdb.connect(str(DB), read_only=True)
    expected = con.execute(RAW_SQL).fetchall()
    con.close()  # DuckDB allows one writer: mf must be able to open the file
    actual = mf_query(tmp_path)
    assert len(expected) == len(actual) == 24, "one row per month of the study period"
    columns = ["active_contracts", "revenue", "energy_consumed", "billed_energy_cost", "avg_price_paid_per_kwh",
               "avg_day_ahead_price", "savings_from_shifting", "avg_savings_per_dynamic_contract"]
    for mon, *values in expected:
        row = actual[str(mon)]
        for name, want in zip(columns, values):
            assert float(row[name]) == pytest.approx(want, rel=1e-6, abs=1e-9), f"{name} in {mon}"
