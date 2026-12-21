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


