"""Pre-build the app's disk cache (cleaned data + risk components) so the first page load is fast.

Usage:
    python -m scripts.build_cache          # Parquet cache only (prices, arrivals, rainfall, risk components)
    python -m scripts.build_cache --sql    # also build + gzip the SQLite warehouse shipped with the repo

The cache lives in data/processed/app_cache and is rebuilt automatically by the app whenever the raw
data files change (content fingerprint). The committed copy lets Streamlit Community Cloud start
without running the memory-heavy build step on the free tier.
"""
import argparse
import gzip
import shutil
import sqlite3
import time

import pandas as pd

from src import sql_store, state


def build_sql(prices: pd.DataFrame, rain: pd.DataFrame) -> None:
    """Build the star-schema warehouse, save it and write the compressed copy used on Cloud."""
    t0 = time.time()
    db = state.CACHE_DIR / "warehouse.sqlite"
    gz = state.CACHE_DIR / "warehouse.sqlite.gz"
    conn = sql_store.build_database(prices, rain)
    tmp_db = db.with_suffix(".build.tmp")
    tmp_db.unlink(missing_ok=True)
    disk = sqlite3.connect(tmp_db)
    conn.backup(disk)
    disk.close()
    conn.close()
    tmp_db.replace(db)

    tmp_gz = gz.with_suffix(".gz.tmp")
    with open(db, "rb") as src, gzip.open(tmp_gz, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst, length=1024 * 1024)
    tmp_gz.replace(gz)
    (state.CACHE_DIR / "warehouse.key").write_text(state.warehouse_key(), encoding="utf-8")
    print(f"warehouse {state.warehouse_key()}: {db.stat().st_size / 1e6:.1f} MB "
          f"(gzip {gz.stat().st_size / 1e6:.1f} MB) in {time.time() - t0:.1f}s")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", action="store_true", help="also build and gzip the SQLite warehouse")
    args = ap.parse_args()

    t0 = time.time()
    key = state.data_key()
    prices, rain, comp, report, source = state.build(key)
    print(f"cache {key}: {len(prices):,} price rows, {len(comp):,} risk rows in {time.time() - t0:.1f}s -> {state.CACHE_DIR}")
    if args.sql:
        # read the compact (categorical / float32) frames back exactly as the app will
        prices = pd.read_parquet(state.CACHE_DIR / "prices.parquet")
        rain = pd.read_parquet(state.CACHE_DIR / "rain.parquet")
        build_sql(prices, rain)


if __name__ == "__main__":
    main()
