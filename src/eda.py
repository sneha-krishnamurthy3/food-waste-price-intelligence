"""EDA helpers producing tidy tables for charts and reports."""
from __future__ import annotations
import pandas as pd


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    return (df.set_index("date").groupby("commodity")[["modal_price", "arrivals_tonnes"]]
            .resample("MS").mean().reset_index())


def market_arrivals(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby(["market", "commodity"])["arrivals_tonnes"].sum().reset_index()


def price_vs_arrivals(df: pd.DataFrame, commodity: str) -> pd.DataFrame:
    d = df[df["commodity"] == commodity].set_index("date")
    return d.groupby("market")[["modal_price", "arrivals_tonnes"]].resample("W").mean().dropna().reset_index()


def with_rain(df: pd.DataFrame, rain: pd.DataFrame) -> pd.DataFrame:
    """Weekly market data joined to the district's weekly rainfall."""
    if rain.empty:
        return pd.DataFrame()
    w = (df.set_index("date").groupby(["commodity", "market", "district"])[["modal_price", "arrivals_tonnes"]]
         .resample("W").mean().reset_index())
    r = rain.set_index("date").groupby("district")["rainfall_mm"].resample("W").sum().reset_index()
    return w.merge(r, on=["district", "date"], how="inner")
