"""Fruit/vegetable grouping and the shared produce dashboard page.

The commodity -> group catalogue comes from AGMARKNET's own commodity list
(data/commodity_groups.csv), so "Fruits" and "Vegetables" follow the official
classification instead of a hand-written list.
"""
from __future__ import annotations

import pandas as pd

from .config import ROOT

GROUPS_PATH = ROOT / "data" / "commodity_groups.csv"


def load_groups() -> pd.DataFrame:
    if not GROUPS_PATH.exists():
        return pd.DataFrame(columns=["commodity", "commodity_id", "group_id", "group_name"])
    return pd.read_csv(GROUPS_PATH)


def commodities_in(group: str) -> list[str]:
    g = load_groups()
    return sorted(g.loc[g["group_name"] == group, "commodity"].dropna().unique())


def filter_group(df: pd.DataFrame, group: str) -> pd.DataFrame:
    return df[df["commodity"].isin(set(commodities_in(group)))].copy()


def commodity_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Per-commodity price stats plus the 30-day price change (last 30d vs previous 30d)."""
    out = df.groupby("commodity").agg(
        avg_price=("modal_price", "mean"), min_price=("modal_price", "min"),
        max_price=("modal_price", "max"), markets=("market", "nunique"),
        rows=("modal_price", "size"))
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


def render_group_page(group: str, title: str, icon: str) -> None:
    """Shared Streamlit page body for the Fruits and Vegetables sections."""
    import plotly.express as px
    import streamlit as st

    from . import state
    from .eda import monthly_trend
    from .visualisations import palette, style

    b = state.get()
    st.title(f"{icon} {title}")
    state.banner()
    df = filter_group(b["prices"], group)
    if df.empty:
        st.info(f"No {group.lower()} appear in the current data or filters. Commodities are matched against "
                f"AGMARKNET's official group list (data/commodity_groups.csv).")
        st.stop()

    latest30 = df[df["date"] > df["date"].max() - pd.Timedelta(days=30)]
    c = st.columns(4)
    c[0].metric("Commodities", df["commodity"].nunique())
    c[1].metric("Markets", df["market"].nunique())
    c[2].metric("Avg price (30d)", f"₹{latest30['modal_price'].mean():,.0f}/q")
    c[3].metric("Latest data", f"{df['date'].max():%d %b %Y}")

    top = df["commodity"].value_counts().head(8).index
    mt = monthly_trend(df[df["commodity"].isin(top)])
    st.plotly_chart(style(palette(px.line(mt, x="date", y="modal_price", color="commodity",
                                        title="Monthly average modal price (₹/quintal)"))),
                    use_container_width=True)

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Commodity price summary")
        st.caption("30-day change compares the last 30 days with the 30 days before.")
        st.dataframe(commodity_summary(df), use_container_width=True,
                     hide_index=True,
                     column_config={"change_30d_%": st.column_config.NumberColumn("30d change %", format="%.1f")})
    with right:
        st.subheader("Top markets")
        st.plotly_chart(style(px.bar(market_summary(df), x="market", y="avg_price",
                                    title="Average modal price by market (₹/quintal)")),
                        use_container_width=True)

    st.subheader("Seasonality")
    st.caption("Seasonal price index: 1.0 is the commodity's average month, >1 means that month is usually "
               "more expensive. Computed from the current data.")
    mat = seasonal_matrix(df)
    st.plotly_chart(style(px.imshow(mat, text_auto=True, aspect="auto", color_continuous_scale="RdYlGn_r",
                                   zmin=0.5, zmax=1.5, labels=dict(x="month", y="commodity", color="index"),
                                   title="Month x commodity seasonal index"), 420),
                    use_container_width=True)
    st.download_button(f"⬇️ Download {group.lower()} data (CSV)", df.to_csv(index=False),
                       f"{group.lower()}_market_data.csv", "text/csv")
