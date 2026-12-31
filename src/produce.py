"""Commodity sections (Vegetables, Fruits, Cereals & Others) and their shared page.

Sections follow AGMARKNET's official commodity groups (data/commodity_groups.csv) with a
small override for names the official list classifies oddly (Beans is a vegetable here
even though AGMARKNET lists it under Pulses) and a case-insensitive match so catalogue
names like "Bitter gourd" and data names like "Bitter Gourd" agree.
"""
from __future__ import annotations

import re
from functools import lru_cache

import pandas as pd

from .config import ROOT

GROUPS_PATH = ROOT / "data" / "commodity_groups.csv"
SECTIONS = ["Vegetables", "Fruits", "Cereals & Others"]

# AGMARKNET lists "Beans" under Pulses, but in this dashboard it belongs with vegetables.
GROUP_OVERRIDES = {"Beans": "Vegetables"}

GROUP_TABS = ["📊 Overview", "🥕 Commodity Intelligence", "⚠️ Surplus & Wastage Risk", "📈 Price Forecasting",
              "🌧️ Weather & Seasonality", "🏪 Market Comparison", "💡 Insights & Recommendations"]


def load_groups() -> pd.DataFrame:
    if not GROUPS_PATH.exists():
        return pd.DataFrame(columns=["commodity", "commodity_id", "group_id", "group_name"])
    return pd.read_csv(GROUPS_PATH)


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", str(name)).strip().lower()


@lru_cache(maxsize=1)
def _group_map() -> dict[str, str]:
    g = load_groups()
    return {_norm(n): grp for n, grp in zip(g["commodity"], g["group_name"])}


def section_of(commodity: str) -> str:
    """Return the dashboard section a commodity belongs to."""
    if commodity in GROUP_OVERRIDES:
        return GROUP_OVERRIDES[commodity]
    grp = _group_map().get(_norm(commodity))
    return grp if grp in ("Vegetables", "Fruits") else "Cereals & Others"


def commodities_in(section: str) -> list[str]:
    """Catalogue commodity names for a section."""
    g = load_groups()
    names = set(g.loc[g["group_name"] == section, "commodity"].astype(str).str.strip())
    names |= {c for c, s in GROUP_OVERRIDES.items() if s == section}
    return sorted(names)


def filter_group(df: pd.DataFrame, section: str) -> pd.DataFrame:
    """Rows of df whose commodity belongs to the given section (dict lookup - fast on millions of rows)."""
    if df is None or df.empty or "commodity" not in df.columns:
        return df.iloc[0:0].copy() if df is not None else pd.DataFrame()
    lookup = {c: section_of(c) for c in df["commodity"].dropna().unique()}
    return df[df["commodity"].map(lookup).eq(section)]   # boolean indexing already returns a copy


# ---------------------------------------------------------------- per-commodity summaries (chart helpers)
def commodity_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Per-commodity price stats plus the 30-day price change (last 30d vs previous 30d)."""
    out = df.groupby("commodity").agg(
        avg_price=("modal_price", "mean"), min_price=("modal_price", "min"),
        max_price=("modal_price", "max"), markets=("market", "nunique"), rows=("modal_price", "size"))
    end = df["date"].max()
    last = df[df["date"] > end - pd.Timedelta(days=30)].groupby("commodity")["modal_price"].mean()
    prev = df[(df["date"] <= end - pd.Timedelta(days=30))
              & (df["date"] > end - pd.Timedelta(days=60))].groupby("commodity")["modal_price"].mean()
    out["change_30d_%"] = ((last / prev - 1) * 100).round(1)
    out[["avg_price", "min_price", "max_price"]] = out[["avg_price", "min_price", "max_price"]].round(0)
    return out.sort_values("rows", ascending=False).reset_index()


def seasonal_matrix(df: pd.DataFrame, top_n: int = 6) -> pd.DataFrame:
    """Month x commodity seasonal price index (1.0 = the commodity's average month)."""
    top = df["commodity"].value_counts().head(top_n).index
    d = df[df["commodity"].isin(top)].copy()
    d["month"] = d["date"].dt.month
    m = d.groupby(["commodity", "month"])["modal_price"].mean().unstack()
    return m.div(m.mean(axis=1), axis=0).round(2)


def market_summary(df: pd.DataFrame, top_n: int = 12) -> pd.DataFrame:
    out = df.groupby("market").agg(avg_price=("modal_price", "mean"), min_price=("modal_price", "min"),
                                  commodities=("commodity", "nunique"), rows=("modal_price", "size"))
    return out.round(0).sort_values("rows", ascending=False).head(top_n).reset_index()


# ---------------------------------------------------------------- section page
def group_page(b: dict, section: str, icon: str, title: str, subtitle: str) -> None:
    """Render a commodity-section page: header, KPIs and the shared analysis sub-tabs."""
    import streamlit as st

    from . import sections, state

    st.title(f"{icon} {title}")
    state.banner()
    st.caption(subtitle)
    df = filter_group(b["prices"], section)
    if df.empty:
        st.info(f"No {section.lower()} commodities are in the current data or the sidebar filters. "
                "Clear the commodity filter or extend the date range to see them.")
        return
    comp = filter_group(b["comp"], section) if b["comp"] is not None and not b["comp"].empty else b["comp"]
    ctx = {**b, "prices": df, "comp": comp}

    last30 = df[df["date"] > df["date"].max() - pd.Timedelta(days=30)]
    c = st.columns(4)
    c[0].metric("Commodities", df["commodity"].nunique())
    c[1].metric("Markets", df["market"].nunique())
    c[2].metric("Avg price (last 30 days)", f"₹{last30['modal_price'].mean():,.0f}/quintal")
    c[3].metric("Latest data", f"{df['date'].max():%d %b %Y}")
    cov = df["arrivals_tonnes"].notna().mean()
    if cov > 0:
        st.caption(f"📦 Daily arrivals are available for **{cov:.0%}** of the rows in this section "
                   f"(district totals from the CEDA AGMARKNET mirror, up to 30 Oct 2025). Where arrivals are missing "
                   f"the risk score uses the remaining signals.")
    else:
        st.caption("📦 No daily-arrivals data is available for these commodities yet, so the arrival-anomaly signal is "
                   "skipped in the risk score and the weights are re-normalised.")

    tabs = st.tabs(GROUP_TABS, key=f"section_tabs_{section}")
    with tabs[0]:
        sections.section_overview(ctx, section)
    with tabs[1]:
        sections.commodity_intelligence(ctx)
    with tabs[2]:
        sections.surplus_risk(ctx)
    with tabs[3]:
        sections.price_forecasting(ctx)
    with tabs[4]:
        sections.weather_analysis(ctx)
    with tabs[5]:
        sections.market_comparison(ctx)
    with tabs[6]:
        sections.insights(ctx)
