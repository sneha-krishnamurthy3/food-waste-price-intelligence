"""Tests for the SQLite warehouse: star schema, views and the SQL query catalog."""
import pandas as pd
import pytest

from src import data_collection as dc
from src import sql_store
from src.preprocessing import clean_prices, clean_rain


@pytest.fixture(scope="module")
def db():
    p, r = dc.generate_sample_data(start="2023-01-01", end="2024-12-31")
    p = p[p["commodity"].isin(["Tomato", "Onion"])]
    prices, _ = clean_prices(p)
    return sql_store.build_database(prices, clean_rain(r))


def test_star_schema_is_loaded(db):
    assert db.execute("SELECT COUNT(*) FROM fact_price").fetchone()[0] > 0
    assert db.execute("SELECT COUNT(*) FROM dim_market").fetchone()[0] > 0
    assert db.execute("SELECT COUNT(*) FROM dim_date").fetchone()[0] > 0
    orphans = db.execute("""
        SELECT COUNT(*) FROM fact_price f
        LEFT JOIN dim_market m USING (market_id)
        LEFT JOIN dim_commodity c USING (commodity_id)
        WHERE m.market_id IS NULL OR c.commodity_id IS NULL""").fetchone()[0]
    assert orphans == 0


def test_views_exist(db):
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'view'")}
    assert {"v_daily_market_price", "v_price_momentum", "v_spike_days", "v_monthly_price",
            "v_seasonal_index", "v_market_gap", "v_arrival_anomaly"} <= names


def test_every_catalog_query_runs(db):
    catalog = sql_store.query_catalog()
    assert len(catalog) >= 8
    allowed_empty = {"Longest price-crash episodes", "Arrival anomalies"}
    for name, q in catalog.items():
        df = sql_store.run(db, q["sql"])
        assert isinstance(df, pd.DataFrame), name
        assert not df.empty or name in allowed_empty, name


def test_rainfall_fact_loaded(db):
    assert db.execute("SELECT COUNT(*) FROM fact_rainfall").fetchone()[0] > 0
