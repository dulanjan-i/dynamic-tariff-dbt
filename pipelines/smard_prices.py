"""Load hourly day-ahead prices for the DE-LU bidding zone from SMARD into DuckDB.

Source:   Bundesnetzagentur | SMARD.de (module 4169, region DE-LU, resolution "hour").
Target:   DuckDB table ``raw_smard.day_ahead_prices_hourly`` (written by dlt).
Grain:    one row per bidding zone per UTC hour.

SMARD publishes its chart data as weekly JSON chunks. An index file lists the start
timestamp (UTC epoch milliseconds) of every chunk, and each chunk holds
``[timestamp_ms, value]`` pairs, with ``null`` values for hours that are not yet known.

The study period is given in Europe/Berlin calendar dates (end exclusive) and converted
to UTC, so that local calendar months are complete. In UTC terms ``--start 2024-01-01``
begins at 2023-12-31T23:00Z. Nothing is converted or shifted otherwise: ``hour_utc`` is
exactly the timestamp SMARD publishes.

Usage:
    python -m pipelines.smard_prices --start 2024-01-01 --end 2026-01-01
"""

from __future__ import annotations

import argparse
import logging
from collections.abc import Iterable, Iterator
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import dlt
from dlt.sources.helpers import requests

log = logging.getLogger("smard_prices")

BASE_URL = "https://www.smard.de/app/chart_data"
MODULE_ID = 4169  # "Großhandelspreise" (day-ahead wholesale price), EUR/MWh
REGION = "DE-LU"  # Germany-Luxembourg bidding zone
RESOLUTION = "hour"
LOCAL_TZ = ZoneInfo("Europe/Berlin")
HOUR_MS = 3_600_000

DEFAULT_DB = Path("data/warehouse.duckdb")
PIPELINES_DIR = Path("data/.dlt_pipelines")
DATASET = "raw_smard"
TABLE = "day_ahead_prices_hourly"


def local_date_to_utc_ms(d: date) -> int:
    """Midnight of a Europe/Berlin calendar date as UTC epoch milliseconds."""
    local_midnight = datetime(d.year, d.month, d.day, tzinfo=LOCAL_TZ)
    return int(local_midnight.astimezone(timezone.utc).timestamp() * 1000)


def select_chunks(index_ts: list[int], start_ms: int, end_ms: int) -> list[int]:
    """Chunk start timestamps that can overlap ``[start_ms, end_ms)``.

    Chunk ``i`` covers ``[index_ts[i], index_ts[i + 1])``. The last chunk is open-ended.
    """
    index_ts = sorted(index_ts)
    selected = []
    for i, ts in enumerate(index_ts):
        chunk_end = index_ts[i + 1] if i + 1 < len(index_ts) else float("inf")
        if ts < end_ms and chunk_end > start_ms:
            selected.append(ts)
    return selected


def parse_series(series: Iterable[list], start_ms: int, end_ms: int) -> Iterator[dict]:
    """Yield price records for ``[start_ms, end_ms)``; hours without a value are skipped."""
    for ts_ms, value in series:
        if value is None or not (start_ms <= ts_ms < end_ms):
            continue
        yield {
            "bidding_zone": REGION,
            "hour_utc": datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc),
            "price_eur_per_mwh": float(value),
        }


def _get_json(url: str) -> dict:
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.json()


def fetch_index() -> list[int]:
    return _get_json(f"{BASE_URL}/{MODULE_ID}/{REGION}/index_{RESOLUTION}.json")["timestamps"]


def fetch_chunk(chunk_ts: int) -> list[list]:
    url = f"{BASE_URL}/{MODULE_ID}/{REGION}/{MODULE_ID}_{REGION}_{RESOLUTION}_{chunk_ts}.json"
    return _get_json(url)["series"]


@dlt.resource(
    name=TABLE,
    write_disposition="merge",  # re-running a period updates rows instead of duplicating them
    primary_key=("bidding_zone", "hour_utc"),
    columns={
        "bidding_zone": {"data_type": "text", "nullable": False},
        "hour_utc": {"data_type": "timestamp", "nullable": False},
        "price_eur_per_mwh": {"data_type": "double", "nullable": False},
    },
)
def day_ahead_prices_hourly(start_ms: int, end_ms: int) -> Iterator[dict]:
    """Hourly DE-LU day-ahead prices in EUR/MWh for ``[start_ms, end_ms)`` (UTC)."""
    chunks = select_chunks(fetch_index(), start_ms, end_ms)
    expected = (end_ms - start_ms) // HOUR_MS
    loaded = 0
    for chunk_ts in chunks:
        for record in parse_series(fetch_chunk(chunk_ts), start_ms, end_ms):
            loaded += 1
            yield record
    if loaded != expected:
        # Not fatal here: gaps are caught by a dbt test and by the synthetic generator.
        log.warning(
            "Loaded %d of %d expected hourly prices (%d missing). "
            "Hours that SMARD has not published yet are skipped.",
            loaded, expected, expected - loaded,
        )
    else:
        log.info("Loaded %d hourly prices, none missing.", loaded)


@dlt.source(name="smard")
def smard_source(start: date, end: date):
    """SMARD day-ahead prices for Europe/Berlin dates ``[start, end)``."""
    return day_ahead_prices_hourly(local_date_to_utc_ms(start), local_date_to_utc_ms(end))


def run(start: date, end: date, db_path: Path = DEFAULT_DB, pipelines_dir: Path = PIPELINES_DIR):
    if end <= start:
        raise ValueError(f"--end ({end}) must be after --start ({start})")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    pipeline = dlt.pipeline(
        pipeline_name="smard_prices",
        destination=dlt.destinations.duckdb(str(db_path)),
        dataset_name=DATASET,
        pipelines_dir=str(pipelines_dir),
    )
    info = pipeline.run(smard_source(start, end))
    log.info("%s", info)
    return info


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--start", type=date.fromisoformat, default=date(2024, 1, 1),
                        help="first Europe/Berlin date, inclusive (default 2024-01-01)")
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 1, 1),
                        help="Europe/Berlin date, exclusive (default 2026-01-01)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help=f"DuckDB file (default {DEFAULT_DB})")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    run(args.start, args.end, args.db)


if __name__ == "__main__":
    main()
