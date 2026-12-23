"""Tests for the fruit/vegetable grouping used by the produce pages."""
import pandas as pd

from src import produce


def test_official_groups_available():
    assert "Tomato" in produce.commodities_in("Vegetables")
    assert "Banana" in produce.commodities_in("Fruits")


def test_filter_group():
    df = pd.DataFrame({"commodity": ["Tomato", "Banana", "Wheat"], "modal_price": [1, 2, 3]})
    assert set(produce.filter_group(df, "Fruits")["commodity"]) == {"Banana"}
    assert set(produce.filter_group(df, "Vegetables")["commodity"]) == {"Tomato"}


def test_summaries():
    df = pd.DataFrame({
        "date": pd.to_datetime(["2024-01-01", "2024-01-15", "2024-03-01", "2024-03-20"] * 2),
        "commodity": ["Tomato"] * 4 + ["Onion"] * 4,
        "market": ["Kolar", "Kolar", "Kolar", "Kolar", "Mysuru", "Mysuru", "Mysuru", "Mysuru"],
        "modal_price": [100.0, 120.0, 150.0, 180.0, 90.0, 95.0, 100.0, 110.0],
    })
    summ = produce.commodity_summary(df)
    assert {"commodity", "avg_price", "change_30d_%"} <= set(summ.columns) and len(summ) == 2
    season = produce.seasonal_matrix(df)
    assert season.shape[0] == 2 and set(season.columns) <= {1, 3}
    markets = produce.market_summary(df)
    assert set(markets["market"]) == {"Kolar", "Mysuru"}
