"""Data-free tests for the SMARD loader: the HTTP layer is replaced by in-memory fakes."""

from datetime import date, datetime, timezone

import duckdb
import pytest

from pipelines import smard_prices as sp

H = sp.HOUR_MS


def ms(y, m, d, h=0):
    return int(datetime(y, m, d, h, tzinfo=timezone.utc).timestamp() * 1000)


def fake_series(start_ms, n, value=lambda i: 50.0 + i):
    return [[start_ms + i * H, value(i)] for i in range(n)]


def test_local_midnight_is_converted_to_utc_with_dst():
    assert sp.local_date_to_utc_ms(date(2024, 1, 1)) == ms(2023, 12, 31, 23)  # CET, UTC+1
    assert sp.local_date_to_utc_ms(date(2024, 7, 1)) == ms(2024, 6, 30, 22)  # CEST, UTC+2


def test_select_chunks_keeps_only_overlapping_chunks():
    index = [100 * H, 268 * H, 436 * H, 604 * H]
    assert sp.select_chunks(index, 270 * H, 440 * H) == [268 * H, 436 * H]
    assert sp.select_chunks(index, 268 * H, 436 * H) == [268 * H]  # end is exclusive
    assert sp.select_chunks(index, 700 * H, 800 * H) == [604 * H]  # the last chunk is open-ended
    assert sp.select_chunks(index, 0, 50 * H) == []


def test_parse_series_drops_nulls_and_applies_half_open_bounds():
    series = fake_series(0, 6)
    series[2][1] = None
    out = list(sp.parse_series(series, 1 * H, 5 * H))
    assert [r["hour_utc"].hour for r in out] == [1, 3, 4]
    assert all(r["bidding_zone"] == "DE-LU" and r["hour_utc"].tzinfo == timezone.utc for r in out)
    assert out[0]["price_eur_per_mwh"] == 51.0


def test_negative_prices_are_kept():
    out = list(sp.parse_series([[0, -12.5]], 0, H))
    assert out[0]["price_eur_per_mwh"] == -12.5


@pytest.fixture
def fake_smard(monkeypatch):
    """Two weekly chunks around the 2024-03-31 DST change, fetched from memory."""
    week1 = ms(2024, 3, 24, 23)  # Monday 2024-03-25 00:00 CET
    week2 = week1 + 167 * H  # DST week: 167 hours long
    chunks = {week1: fake_series(week1, 167), week2: fake_series(week2, 168)}
    monkeypatch.setattr(sp, "fetch_index", lambda: sorted(chunks))
    monkeypatch.setattr(sp, "fetch_chunk", lambda ts: chunks[ts])
    return chunks


def test_pipeline_loads_period_and_is_idempotent(fake_smard, tmp_path):
    db = tmp_path / "w.duckdb"
    kwargs = dict(db_path=db, pipelines_dir=tmp_path / "dlt")
    sp.run(date(2024, 3, 26), date(2024, 4, 2), **kwargs)  # 7 local days, one is 23 hours long
    sp.run(date(2024, 3, 26), date(2024, 4, 2), **kwargs)  # re-run must not duplicate rows
    con = duckdb.connect(str(db), read_only=True)
    n, distinct, lo, hi = con.execute(
        f"select count(*), count(distinct hour_utc), min(hour_utc), max(hour_utc) from raw_smard.{sp.TABLE}"
    ).fetchone()
    assert n == distinct == 7 * 24 - 1
    assert lo == datetime(2024, 3, 25, 23, tzinfo=timezone.utc)  # local 2024-03-26 00:00 CET
    assert hi == datetime(2024, 4, 1, 21, tzinfo=timezone.utc)  # local 2024-04-01 23:00 CEST


def test_pipeline_warns_about_missing_hours(fake_smard, tmp_path, caplog):
    week1 = min(fake_smard)
    fake_smard[week1][5][1] = None
    with caplog.at_level("WARNING", logger="smard_prices"):
        sp.run(date(2024, 3, 25), date(2024, 3, 27), db_path=tmp_path / "w.duckdb", pipelines_dir=tmp_path / "dlt")
    assert "1 missing" in caplog.text


def test_end_must_follow_start(tmp_path):
    with pytest.raises(ValueError):
        sp.run(date(2024, 1, 2), date(2024, 1, 2), db_path=tmp_path / "w.duckdb")
