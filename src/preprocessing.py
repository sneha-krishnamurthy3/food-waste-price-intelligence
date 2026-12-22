"""Cleaning & validation. Outliers are FLAGGED, never silently deleted."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .config import COMMODITY_ALIASES, MARKET_ALIASES, DISTRICT_ALIASES


def _std_name(s: pd.Series, aliases: dict) -> pd.Series:
    s = s.astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    low = s.str.lower()
    return low.map(aliases).fillna(s.str.title())


def parse_dates(s: pd.Series) -> pd.Series:
    """ISO dates (YYYY-MM-DD) first; everything else (AGMARKNET dd/mm/yyyy, '06 Aug 2006') day-first."""
    s = s.astype(str).str.strip()
    iso = pd.to_datetime(s.where(s.str.match(r"^\d{4}-\d{2}-\d{2}")), errors="coerce", format="ISO8601")
    rest = pd.to_datetime(s.where(iso.isna()), errors="coerce", dayfirst=True, format="mixed")
    return iso.fillna(rest).dt.normalize()


def clean_prices(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Return (clean_df, quality_report)."""
    df = raw.copy()
    rep = {"rows_in": len(df)}
    df["date"] = parse_dates(df["date"])
    for c in ["min_price", "max_price", "modal_price", "arrivals_tonnes"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["commodity"] = _std_name(df["commodity"], COMMODITY_ALIASES)
    df["market"] = _std_name(df["market"], MARKET_ALIASES)
    for c in ["state", "variety"]:
        df[c] = df[c].astype(object).fillna("Unknown").astype(str).str.strip().str.title()
    df["district"] = _std_name(df["district"].astype(object).fillna("Unknown"), DISTRICT_ALIASES)

    rep["invalid_dates"] = int(df["date"].isna().sum())
    df = df.dropna(subset=["date"])
    rep["missing_modal_before"] = int(df["modal_price"].isna().sum())
    # impute modal from min/max midpoint where possible (documented, not invented)
    mid = df[["min_price", "max_price"]].mean(axis=1)
    df["modal_imputed"] = df["modal_price"].isna() & mid.notna()
    df.loc[df["modal_imputed"], "modal_price"] = mid[df["modal_imputed"]]
    rep["modal_imputed_from_min_max"] = int(df["modal_imputed"].sum())

    invalid = (df["modal_price"] <= 0) | df["modal_price"].isna()
    rep["invalid_prices_removed"] = int(invalid.sum())
    df = df[~invalid]
    rep["min_gt_max_flagged"] = int((df["min_price"] > df["max_price"]).sum())
    rep["negative_arrivals_set_nan"] = int((df["arrivals_tonnes"] < 0).sum())
    df.loc[df["arrivals_tonnes"] < 0, "arrivals_tonnes"] = np.nan

    before = len(df)
    # exact duplicates are dropped; rows for the same key from different files (e.g. a data.gov.in price
    # file + an AGMARKNET arrivals export) are merged, taking the first non-missing value per column
    df = df.drop_duplicates()
    df = df.groupby(["date", "market", "commodity", "variety"], as_index=False, sort=False).first()
    rep["duplicates_removed"] = before - len(df)
    df = df.sort_values(["commodity", "market", "date"]).reset_index(drop=True)

    # robust outlier flag: |price - rolling median| / rolling MAD > 5
    g = df.groupby(["commodity", "market"])["modal_price"]
    med = g.transform(lambda s: s.rolling(31, min_periods=7, center=True).median())
    mad = g.transform(lambda s: (s - s.rolling(31, min_periods=7, center=True).median()).abs()
                      .rolling(31, min_periods=7, center=True).median())
    df["price_outlier_flag"] = ((df["modal_price"] - med).abs() / (1.4826 * mad + 1e-9)) > 5
    rep["price_outliers_flagged"] = int(df["price_outlier_flag"].sum())
    rep["missing_arrivals"] = int(df["arrivals_tonnes"].isna().sum())
    rep["rows_out"] = len(df)
    return df, rep


def clean_rain(raw: pd.DataFrame) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame(columns=["date", "district", "rainfall_mm", "source"])
    df = raw.copy()
    df["date"] = parse_dates(df["date"])
    df["district"] = _std_name(df["district"], DISTRICT_ALIASES)
    df["rainfall_mm"] = pd.to_numeric(df["rainfall_mm"], errors="coerce").clip(lower=0)
    return df.dropna(subset=["date"]).drop_duplicates(["date", "district"])


def daily_series(df: pd.DataFrame, commodity: str, market: str | None = None) -> pd.DataFrame:
    """Daily modal price & arrivals for one commodity (one market or arrival-weighted across markets)."""
    d = df[df["commodity"] == commodity]
    if market:
        d = d[d["market"] == market]
    if d.empty:
        return pd.DataFrame(columns=["modal_price", "arrivals_tonnes"])
    w = d["arrivals_tonnes"].fillna(1)
    d = d.assign(pw=d["modal_price"] * w, w=w)
    out = d.groupby("date").agg(pw=("pw", "sum"), w=("w", "sum"), arrivals_tonnes=("arrivals_tonnes", "sum"))
    out["modal_price"] = out["pw"] / out["w"]
    return out[["modal_price", "arrivals_tonnes"]].asfreq("D")
