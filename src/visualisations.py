"""Plotly chart helpers with one consistent theme."""
from __future__ import annotations
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from .config import RISK_COLOURS, PRICE_UNIT

PALETTE = ["#2e7d32", "#1565c0", "#ef6c00", "#6a1b9a", "#00838f", "#ad1457", "#558b2f", "#4e342e"]
TEMPLATE = "plotly_white"


def style(fig: go.Figure, h: int = 380) -> go.Figure:
    # Left-aligned titles keep clear of Plotly's hover toolbar in the top-right corner.
    fig.update_layout(template=TEMPLATE, height=h, margin=dict(l=10, r=10, t=56, b=10),
                      title=dict(x=0, xanchor="left"),
                      modebar=dict(orientation="h", remove=["lasso2d", "select2d"]),
                      dragmode="zoom",
                      legend=dict(orientation="h", y=-0.2), colorway=PALETTE, hovermode="x unified")
    return fig


def palette(fig: go.Figure) -> go.Figure:
    """Give scatter/line traces the app palette in order.

    Plotly Express bakes its default colours when the figure is created, so the
    `colorway` set later in style() cannot override them; without this the line
    colours change whenever the number of categories changes.
    """
    for i, tr in enumerate(fig.data):
        if tr.type == "scatter":
            tr.line.color = PALETTE[i % len(PALETTE)]
    return fig


def line(df, x, y, color=None, title="", ytitle=PRICE_UNIT):
    return style(palette(px.line(df, x=x, y=y, color=color, title=title, labels={y: ytitle} if isinstance(y, str) else None)))


def price_with_ma(ts: pd.DataFrame, title=""):
    fig = go.Figure()
    fig.add_scatter(x=ts.index, y=ts["modal_price"], name="Modal price", mode="lines", line=dict(width=1, color="#90a4ae"))
    fig.add_scatter(x=ts.index, y=ts["ma7"], name="7-day MA", line=dict(color="#2e7d32"))
    fig.add_scatter(x=ts.index, y=ts["ma30"], name="30-day MA", line=dict(color="#ef6c00"))
    fig.update_layout(title=title, yaxis_title=PRICE_UNIT)
    return style(fig)


def risk_bar(df, x, y="risk_score", cat="risk_category", title=""):
    fig = px.bar(df, x=x, y=y, color=cat, color_discrete_map=RISK_COLOURS, title=title,
                 category_orders={cat: list(RISK_COLOURS)}, hover_data=df.columns)
    fig.update_yaxes(range=[0, 1])
    fig.update_xaxes(tickangle=-30)
    fig = style(fig)
    fig.update_layout(legend=dict(y=-0.38, yanchor="top"), margin=dict(b=70))
    return fig


def forecast_chart(hist: pd.Series, fc: pd.DataFrame, test_preds: pd.DataFrame | None = None, title=""):
    fig = go.Figure()
    fig.add_scatter(x=hist.index, y=hist.values, name="Actual", line=dict(color="#37474f"))
    if test_preds is not None:
        for c in test_preds.columns.drop("actual"):
            fig.add_scatter(x=test_preds.index, y=test_preds[c], name=f"Test: {c}", line=dict(dash="dot"))
    fig.add_scatter(x=fc.index, y=fc["upper"], line=dict(width=0), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=fc.index, y=fc["lower"], fill="tonexty", fillcolor="rgba(46,125,50,0.18)",
                    line=dict(width=0), name="95% interval")
    fig.add_scatter(x=fc.index, y=fc["forecast"], name="Forecast", line=dict(color="#2e7d32", width=3))
    fig.update_layout(title=title, yaxis_title=PRICE_UNIT)
    return style(fig, 430)


def heatmap(m: pd.DataFrame, title=""):
    return style(px.imshow(m, text_auto=True, color_continuous_scale="RdBu_r", zmin=-1, zmax=1, title=title,
                           aspect="auto"), 420)
