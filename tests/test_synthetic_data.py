"""Data-free tests for the synthetic generator. Prices are made up; no network, no real data."""

from dataclasses import replace
from datetime import date, datetime, timezone

import duckdb
import numpy as np
import pytest

from scripts import generate_synthetic_data as g

N_HH = 40


def utc_axis(first_utc: datetime, n_hours: int) -> np.ndarray:
    start = np.datetime64(first_utc.replace(tzinfo=None), "s")
    return start + np.arange(n_hours) * np.timedelta64(3600, "s")


@pytest.fixture(scope="module")
def spring():
    """2024-03-28 .. 2024-04-04 local (7 days, spans the 2024-03-31 spring-forward day)."""
    cal = g.build_calendar(utc_axis(datetime(2024, 3, 27, 23), 7 * 24 - 1))
    prices = np.random.default_rng(1).normal(80, 40, cal.n_hours)
    return cal, prices


@pytest.fixture(scope="module")
def autumn():
    """2024-10-24 .. 2024-10-30 local (spans the 25-hour 2024-10-27 day)."""
    cal = g.build_calendar(utc_axis(datetime(2024, 10, 23, 22), 7 * 24 + 1))
    prices = np.random.default_rng(2).normal(80, 40, cal.n_hours)
    return cal, prices


def households(seed=7, n=N_HH, **overrides):
    a = replace(g.A, **overrides)
    return g.generate_households(np.random.default_rng(seed), n, a), a


def all_flags(hh, **flags):
    return {**hh, **{k: np.full(len(hh["has_ev"]), v) for k, v in flags.items()}}


# ---- calendar ------------------------------------------------------------------------
def test_calendar_dst_days_have_23_and_25_hours(spring, autumn):
    for (cal, _), day, expected in ((spring, date(2024, 3, 31), 23), (autumn, date(2024, 10, 27), 25)):
        assert (cal.local_date == day.toordinal()).sum() == expected


def test_calendar_rejects_gaps_and_non_midnight_start():
    axis = utc_axis(datetime(2024, 3, 27, 23), 48)
    with pytest.raises(ValueError, match="gap-free"):
        g.build_calendar(np.delete(axis, 10))
    with pytest.raises(ValueError, match="midnight"):
        g.build_calendar(axis[5:])


# ---- contracts -----------------------------------------------------------------------
@pytest.mark.parametrize("seed", range(5))
def test_contracts_never_overlap_and_align_to_month_boundaries(seed):
    contracts = g.generate_contracts(np.random.default_rng(seed), 300, 24, date(2024, 1, 1))
    by_hh = {}
    for c in contracts:
        assert c["start_date"].day == 1
        if c["end_date"] is not None:
            assert (c["end_date"] + (date.resolution)).day == 1  # last day of a month
            assert c["end_date"] >= c["start_date"]
        by_hh.setdefault(c["household_idx"], []).append(c)
    assert set(by_hh) <= set(range(1, 301))
    for cs in by_hh.values():
        cs.sort(key=lambda c: c["start_date"])
        for earlier, later in zip(cs, cs[1:]):
            assert earlier["end_date"] is not None and earlier["end_date"] < later["start_date"]


def test_churn_and_resigns_both_occur():
    contracts = g.generate_contracts(np.random.default_rng(3), 500, 24, date(2024, 1, 1))
    assert any(c["end_date"] is not None for c in contracts)  # churn
    per_hh = np.bincount([c["household_idx"] for c in contracts])
    assert per_hh.max() >= 2  # at least one re-sign


def test_contract_masks_reject_overlap(spring):
    cal, _ = spring
    c = {"household_idx": 1, "tariff_id": "DYN-1", "start_date": date(2024, 3, 1), "end_date": None}
    with pytest.raises(ValueError, match="overlapping"):
        g.contract_masks([c, {**c, "tariff_id": "FIX-1"}], 1, cal)


def test_contract_masks_cover_the_right_hours(spring):
    cal, _ = spring
    c = {"household_idx": 1, "tariff_id": "DYN-1", "start_date": date(2024, 3, 1), "end_date": date(2024, 3, 31)}
    active, dynamic = g.contract_masks([c], 2, cal)
    assert active[0].sum() == 4 * 24 - 1 + 0  # 28..31 March local = 3 full days + the 23-hour DST day
    assert (active == dynamic).all() and not active[1].any()


# ---- consumption ---------------------------------------------------------------------
def test_same_seed_same_data_different_seed_different_data(spring):
    cal, prices = spring
    dyn = np.zeros((N_HH, cal.n_hours), dtype=bool)

    def total(seed):
        hh, a = households(seed)
        return g.simulate_consumption(np.random.default_rng(seed), hh, cal, prices, dyn, a).total

    assert np.array_equal(total(1), total(1))
    assert not np.array_equal(total(1), total(2))


def test_consumption_is_finite_and_non_negative(spring, autumn):
    for cal, prices in (spring, autumn):
        hh, a = households()
        dyn = np.ones((N_HH, cal.n_hours), dtype=bool)
        cons = g.simulate_consumption(np.random.default_rng(0), hh, cal, prices, dyn, a)
        for part in (cons.base, cons.ev, cons.heat_pump, cons.total):
            assert np.isfinite(part).all() and (part >= 0).all()


def test_fixed_tariff_consumption_ignores_prices(spring):
    cal, prices = spring
    hh, a = households(p_ev=0.5, p_heat_pump=0.5)
    fixed = np.zeros((N_HH, cal.n_hours), dtype=bool)
    run = lambda p: g.simulate_consumption(np.random.default_rng(0), hh, cal, p, fixed, a).total
    assert np.array_equal(run(prices), run(prices[::-1].copy()))


def test_shifting_conserves_energy_but_lowers_the_price_paid(spring):
    cal, prices = spring
    hh, a = households(p_ev=0.6, p_heat_pump=0.6)
    run = lambda dyn: g.simulate_consumption(np.random.default_rng(0), hh, cal, prices, dyn, a)
    fixed, dynamic = run(np.zeros((N_HH, cal.n_hours), bool)), run(np.ones((N_HH, cal.n_hours), bool))
    assert np.array_equal(fixed.base, dynamic.base)
    for part in ("ev", "heat_pump"):
        f, d = getattr(fixed, part), getattr(dynamic, part)
        assert np.allclose(f.sum(axis=1), d.sum(axis=1)), f"{part}: shifting must not create or destroy energy"
        assert (d @ prices).sum() < (f @ prices).sum(), f"{part}: shifting should lower the cost"


def test_heat_pump_energy_conserved_per_day_on_dst_days(spring, autumn):
    for cal, prices in (spring, autumn):
        hh, a = households(p_heat_pump=1.0)
        f = g.simulate_consumption(np.random.default_rng(0), hh, cal, prices, np.zeros((N_HH, cal.n_hours), bool), a)
        d = g.simulate_consumption(np.random.default_rng(0), hh, cal, prices, np.ones((N_HH, cal.n_hours), bool), a)
        for day in np.unique(cal.local_date):
            m = cal.local_date == day
            assert np.allclose(f.heat_pump[:, m].sum(axis=1), d.heat_pump[:, m].sum(axis=1))


def test_full_shift_puts_heat_pump_load_in_the_cheaper_half_of_each_day(autumn):
    cal, prices = autumn
    hh, a = households(p_heat_pump=1.0, shift_share=1.0)
    cons = g.simulate_consumption(np.random.default_rng(0), hh, cal, prices, np.ones((N_HH, cal.n_hours), bool), a)
    for day in np.unique(cal.local_date):
        idx = np.flatnonzero(cal.local_date == day)
        cheap = idx[np.argsort(prices[idx], kind="stable")[: len(idx) // 2]]
        pricey = np.setdiff1d(idx, cheap)
        assert np.allclose(cons.heat_pump[:, pricey], 0)


def test_ev_without_shifting_starts_charging_at_plug_in_time(spring):
    cal, prices = spring
    hh, a = households(p_ev=1.0, shift_share=1.0)
    cons = g.simulate_consumption(np.random.default_rng(0), hh, cal, prices, np.zeros((N_HH, cal.n_hours), bool), a)
    ev = cons.ev
    assert ev.max() <= a.ev_wallbox_kw + 1e-9
    in_window = (cal.local_hour >= a.ev_window_start_hour) | (cal.local_hour < a.ev_window_end_hour)
    assert np.allclose(ev[:, ~in_window], 0)  # never charges outside the 18:00-07:00 window
    # Default charging is front-loaded: the 18:00 hour is the busiest hour of a charging night.
    assert ev[:, cal.local_hour == a.ev_window_start_hour].sum() >= ev[:, cal.local_hour == 22].sum()


def test_full_shift_ev_charges_in_the_cheapest_hours_of_the_night(spring):
    cal, _ = spring
    # Make the cheapest hours of every night obvious: 02:00 and 03:00 local are by far the cheapest.
    prices = np.where(np.isin(cal.local_hour, (2, 3)), -50.0, 100.0) + np.arange(cal.n_hours) * 1e-6
    hh, a = households(p_ev=1.0, shift_share=1.0)
    cons = g.simulate_consumption(np.random.default_rng(0), hh, cal, prices, np.ones((N_HH, cal.n_hours), bool), a)
    night = np.where(cal.local_hour >= a.ev_window_start_hour, cal.local_date,
                     np.where(cal.local_hour < a.ev_window_end_hour, cal.local_date - 1, -1))
    cheap = np.isin(cal.local_hour, (2, 3))
    checked = 0
    for d in np.unique(night[night >= 0]):
        m = night == d
        total, in_cheap = cons.ev[:, m].sum(axis=1), cons.ev[:, m & cheap].sum(axis=1)
        # The cheap hours take as much as the wallbox allows; only the rest spills over. On the
        # spring DST night local 02:00 does not exist, so only one cheap hour is available.
        n_cheap = int((m & cheap).sum())
        assert n_cheap in (0, 1, 2)  # 0: the night is cut off at the end of the window (no charging simulated)
        assert np.allclose(in_cheap, np.minimum(total, n_cheap * a.ev_wallbox_kw))
        checked += int((total > 0).sum())
    assert checked > 0  # the test must have exercised real charging events


# ---- end to end ----------------------------------------------------------------------
def test_generate_writes_labelled_tables_consistent_with_prices(tmp_path, spring):
    cal, prices = spring
    db = tmp_path / "w.duckdb"
    con = duckdb.connect(str(db))
    con.execute("create schema raw_smard")
    con.execute("create table raw_smard.day_ahead_prices_hourly(bidding_zone varchar, hour_utc timestamptz, "
                "price_eur_per_mwh double)")
    con.executemany("insert into raw_smard.day_ahead_prices_hourly values ('DE-LU', ?, ?)",
                    [[datetime.fromtimestamp(int(t), tz=timezone.utc), float(p)]
                     for t, p in zip(cal.hours_utc.astype("int64"), prices)])
    con.close()

    summary = g.generate(db, n_households=60, seed=5)

    con = duckdb.connect(str(db), read_only=True)
    q = lambda s: con.execute(s).fetchall()
    assert q("select count(*) from raw_synthetic.households")[0][0] == 60
    assert q("select count(*) from raw_synthetic.smart_meter_hourly")[0][0] == summary["meter_rows"] > 0
    assert q("select count(*) from raw_synthetic.smart_meter_hourly m left join raw_smard.day_ahead_prices_hourly p "
             "using (hour_utc) where p.hour_utc is null")[0][0] == 0
    assert q("select count(*) from (select 1 from raw_synthetic.smart_meter_hourly group by household_id, hour_utc "
             "having count(*) > 1)")[0][0] == 0
    assert q("select min(kwh) from raw_synthetic.smart_meter_hourly")[0][0] >= 0
    assert {r[0] for r in q("select tariff_id from raw_synthetic.tariffs")} == {"DYN-1", "FIX-1"}
    labels = q("select comment from duckdb_tables() where schema_name = 'raw_synthetic'")
    assert len(labels) == 4 and all(l[0].startswith("SYNTHETIC DATA") for l in labels)

    first = q("select household_id, hour_utc, kwh from raw_synthetic.smart_meter_hourly order by 1, 2")
    con.close()

    g.generate(db, n_households=60, seed=5)  # same seed, same db: identical rerun
    con = duckdb.connect(str(db), read_only=True)
    assert q("select household_id, hour_utc, kwh from raw_synthetic.smart_meter_hourly order by 1, 2") == first
