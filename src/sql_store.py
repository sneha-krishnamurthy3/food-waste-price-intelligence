"""SQLite warehouse over the cleaned market data: star schema, views and a query catalog.

The SQL itself lives in sql/*.sql so it can be read, reviewed and reused outside
the app (any SQLite client works on the database this module builds).
"""
from __future__ import annotations

import gzip
import re
import shutil
import sqlite3
from pathlib import Path

import pandas as pd

from .config import ROOT

SQL_DIR = ROOT / "sql"


def read_sql_file(name: str) -> str:
    return (SQL_DIR / name).read_text(encoding="utf-8")


def _iso(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce").dt.strftime("%Y-%m-%d")


def build_database(prices: pd.DataFrame, rain: pd.DataFrame) -> sqlite3.Connection:
    """Load cleaned prices/rainfall into an in-memory star schema and create the views."""
    # Streamlit reruns scripts on different threads, so the cached connection must allow that.
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.executescript(read_sql_file("01_schema.sql"))

    price_dates = _iso(prices["date"]).dropna() if not prices.empty else pd.Series(dtype=str)
    rain_dates = _iso(rain["date"]).dropna() if not rain.empty else pd.Series(dtype=str)
    dates = pd.Series(sorted(set(price_dates) | set(rain_dates)), dtype="object")
    if not dates.empty:
        d = pd.to_datetime(dates)
        pd.DataFrame({
            "date_id": dates, "year": d.dt.year, "quarter": d.dt.quarter, "month": d.dt.month,
            "month_name": d.dt.month_name(), "day": d.dt.day, "weekday": d.dt.day_name(),
        }).to_sql("dim_date", conn, if_exists="append", index=False)

    if not prices.empty:
        mk = (prices[["state", "district", "market"]].drop_duplicates()
              .sort_values(["state", "district", "market"]).reset_index(drop=True))
        mk.insert(0, "market_id", range(1, len(mk) + 1))
        mk.to_sql("dim_market", conn, if_exists="append", index=False)

        cm = (prices[["commodity", "variety"]].drop_duplicates()
              .sort_values(["commodity", "variety"]).reset_index(drop=True))
        cm.insert(0, "commodity_id", range(1, len(cm) + 1))
        cm.to_sql("dim_commodity", conn, if_exists="append", index=False)

        f = prices.merge(mk, on=["state", "district", "market"]).merge(cm, on=["commodity", "variety"])
        fact = pd.DataFrame({
            "date_id": _iso(f["date"]),
            "market_id": f["market_id"].astype(int),
            "commodity_id": f["commodity_id"].astype(int),
            "min_price": f["min_price"], "max_price": f["max_price"], "modal_price": f["modal_price"],
            "arrivals_tonnes": f["arrivals_tonnes"],
            "price_outlier": f["price_outlier_flag"].astype(int) if "price_outlier_flag" in f else 0,
        }).dropna(subset=["date_id"]).drop_duplicates(["date_id", "market_id", "commodity_id"], keep="first")
        fact.to_sql("fact_price", conn, if_exists="append", index=False)

    if not rain.empty:
        fr = pd.DataFrame({"date_id": _iso(rain["date"]), "district": rain["district"],
                           "rainfall_mm": rain["rainfall_mm"]})
        fr.dropna(subset=["date_id"]).drop_duplicates(["date_id", "district"]).to_sql(
            "fact_rainfall", conn, if_exists="append", index=False)

    conn.executescript(read_sql_file("02_views.sql"))
    return conn


def query_catalog() -> dict[str, dict]:
    """Parse sql/03_analysis.sql into {name: {'description': ..., 'sql': ...}}."""
    text = read_sql_file("03_analysis.sql")
    catalog: dict[str, dict] = {}
    for block in re.split(r"^-- name:\s*", text, flags=re.M)[1:]:
        lines = block.splitlines()
        name = lines[0].strip()
        description, body = "", []
        for line in lines[1:]:
            if line.startswith("-- description:"):
                description = line.split(":", 1)[1].strip()
            else:
                body.append(line)
        sql = "\n".join(body).strip()
        if name and sql:
            catalog[name] = {"description": description, "sql": sql}
    return catalog


def run(conn: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn)


def _open_existing(path: Path, meta: Path, key: str) -> sqlite3.Connection | None:
    """Open the on-disk warehouse if it exists and was built for the same data key."""
    if path.exists() and meta.exists():
        try:
            if meta.read_text(encoding="utf-8").strip() == key:
                conn = sqlite3.connect(path, check_same_thread=False)
                conn.execute("PRAGMA cache_size=-16384")  # 16 MB page cache: ~2x faster queries on the disk warehouse
                conn.execute("SELECT COUNT(*) FROM fact_price").fetchone()
                return conn
        except sqlite3.Error:
            pass
    return None


def _restore_compressed(path: Path, meta: Path, key: str) -> sqlite3.Connection | None:
    """Restore the prebuilt warehouse shipped as ``warehouse.sqlite.gz`` (low memory, ~2 s).

    Streaming decompression keeps this cheap on free-tier hosts where building the warehouse
    in memory can exceed the memory limit.
    """
    gz = path.with_name(path.name + ".gz")
    if not (gz.exists() and meta.exists()):
        return None
    tmp = path.with_name(path.name + ".restore.tmp")
    try:
        if meta.read_text(encoding="utf-8").strip() != key:
            return None
        with gzip.open(gz, "rb") as src, open(tmp, "wb") as dst:
            shutil.copyfileobj(src, dst, length=1024 * 1024)
        tmp.replace(path)
        return _open_existing(path, meta, key)
    except (OSError, sqlite3.Error):
        tmp.unlink(missing_ok=True)
        return None


def open_cached_database(path, key: str, prices: pd.DataFrame, rain: pd.DataFrame) -> sqlite3.Connection:
    """Open the SQLite warehouse, reusing the copy saved at ``path`` when its key matches.

    Order: existing warehouse on disk -> shipped compressed copy -> build from the DataFrames.
    """
    path = Path(path)
    meta = path.with_suffix(".key")
    conn = _open_existing(path, meta, key)
    if conn is not None:
        return conn
    conn = _restore_compressed(path, meta, key)
    if conn is not None:
        return conn
    conn = build_database(prices, rain)
    try:
        tmp = path.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        disk = sqlite3.connect(tmp)
        conn.backup(disk)
        disk.close()
        tmp.replace(path)
        meta.write_text(key, encoding="utf-8")
    except Exception:
        pass  # disk cache is optional
    return conn


def schema_overview(conn: sqlite3.Connection) -> pd.DataFrame:
    """Tables and views with their column/row counts, for display in the app.

    Row counts are only computed for real tables - counting a window-function view would recompute the
    whole view (tens of seconds on the full data), so views get a blank row count.
    """
    objects = pd.read_sql_query(
        "SELECT type, name FROM sqlite_master WHERE type IN ('table', 'view') "
        "AND name NOT LIKE 'sqlite_%' ORDER BY type DESC, name", conn)
    counts = []
    for name, typ in zip(objects["name"], objects["type"]):
        n = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] if typ == "table" else None
        cols = len(conn.execute(f'PRAGMA table_info("{name}")').fetchall())
        counts.append({"rows": n, "columns": cols})
    return pd.concat([objects, pd.DataFrame(counts)], axis=1)
