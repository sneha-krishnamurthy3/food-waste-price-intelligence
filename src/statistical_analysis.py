"""Descriptive statistics, change metrics, seasonality and anomaly detection."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

STAT_HELP = {
    "Mean": "Average modal price over the period.",
    "Median": "Middle value; robust to occasional spikes.",
    "Std dev": "Typical distance of prices from the mean (₹/quintal).",
    "CV %": "Coefficient of variation = std/mean×100. Higher = less stable prices; comparable across commodities.",
    "Arrival z": "How many standard deviations arrivals are above that calendar month's historical average.",
    "MA": "Moving average smooths day-to-day noise to show the trend.",
}


def summary_stats(df: pd.DataFrame, by=("commodity",)) -> pd.DataFrame:
    g = df.groupby(list(by))
    out = g["modal_price"].agg(["mean", "median", "std", "min", "max", "count"])
    out["cv_pct"] = out["std"] / out["mean"] * 100
    out["avg_arrivals_t"] = g["arrivals_tonnes"].mean()
    return out.round(1).reset_index()


def change_metrics(s: pd.Series) -> dict:
    """Latest daily / weekly / monthly % change on a daily price series (gaps forward-filled ≤7d)."""
    s = s.ffill(limit=7).dropna()
    if len(s) < 31:
        return {}
    last = s.iloc[-1]
    pct = lambda k: (last / s.iloc[-1 - k] - 1) * 100
    return {"daily_%": pct(1), "weekly_%": pct(7), "monthly_%": pct(30)}


def add_rolling(ts: pd.DataFrame) -> pd.DataFrame:
    ts = ts.copy()
    p = ts["modal_price"].ffill(limit=7)
    ts["ma7"], ts["ma30"] = p.rolling(7, min_periods=3).mean(), p.rolling(30, min_periods=10).mean()
    ts["ret"] = np.log(p).diff()
    ts["vol30"] = ts["ret"].rolling(30, min_periods=15).std() * np.sqrt(30) * 100
    return ts


def arrival_anomaly(ts: pd.DataFrame) -> pd.Series:
    """Seasonally-adjusted z-score of 7-day mean arrivals vs same calendar month history."""
    a = ts["arrivals_tonnes"].replace(0, np.nan).rolling(7, min_periods=3).mean()
    m = ts.index.month
    mu = a.groupby(m).transform("mean")
    sd = a.groupby(m).transform("std")
    return (a - mu) / sd.replace(0, np.nan)


def seasonal_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Monthly seasonal index = month mean / annual mean (per commodity)."""
    d = df.assign(month=df["date"].dt.month)
    m = d.groupby(["commodity", "month"])[["modal_price", "arrivals_tonnes"]].mean()
    idx = m / m.groupby(level=0).transform("mean")
    return idx.add_suffix("_index").reset_index()


def detect_anomalies(ts: pd.DataFrame, contamination: float = 0.03) -> pd.DataFrame:
    """Isolation Forest on [arrival z, 7d price change, 30d vol] vs simple |z|>3 baseline."""
    t = add_rolling(ts)
    t["arr_z"] = arrival_anomaly(ts)
    t["chg7"] = t["modal_price"].ffill(limit=7).pct_change(7, fill_method=None) * 100
    feats = t[["arr_z", "chg7", "vol30"]].dropna()
    t["iforest_anomaly"] = False
    t["zscore_anomaly"] = False
    if len(feats) > 60:
        iso = IsolationForest(contamination=contamination, random_state=0).fit(feats)
        t.loc[feats.index, "iforest_anomaly"] = iso.predict(feats) == -1
        z = (feats - feats.mean()) / feats.std()
        t.loc[feats.index, "zscore_anomaly"] = (z.abs() > 3).any(axis=1)
    return t


def correlation_table(ts: pd.DataFrame, rain: pd.Series | None = None) -> pd.DataFrame:
    w = ts[["modal_price", "arrivals_tonnes"]].resample("W").mean()
    if rain is not None and not rain.empty:
        w["rainfall_mm_week"] = rain.resample("W").sum()
        w["rainfall_prev_week"] = w["rainfall_mm_week"].shift(1)
    w["price_change_next_week_%"] = w["modal_price"].pct_change(fill_method=None).shift(-1) * 100
    return w.corr(method="spearman").round(2)
