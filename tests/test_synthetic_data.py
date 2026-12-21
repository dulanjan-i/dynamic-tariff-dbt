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


