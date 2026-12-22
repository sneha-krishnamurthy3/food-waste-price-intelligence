"""Shared app state: loading, cleaning and filtering (cached)."""
from __future__ import annotations
import pandas as pd
import streamlit as st
from . import data_collection as dc
from .preprocessing import clean_prices, clean_rain
from .risk_scoring import all_components


@st.cache_data(show_spinner="Cleaning data…")
def prepare(raw_prices: pd.DataFrame, raw_rain: pd.DataFrame):
    prices, report = clean_prices(raw_prices)
    return prices, clean_rain(raw_rain), report


@st.cache_data(show_spinner="Computing risk indicators…")
def risk_components(prices: pd.DataFrame, rain: pd.DataFrame, weights: tuple):
    return all_components(prices, rain, dict(weights))


def get() -> dict:
    """Return the current filtered dataset bundle set by app.py's sidebar."""
    if "bundle" not in st.session_state:
        st.warning("This page was opened directly. Go to the **Overview** page first so the data and filters load.")
        st.stop()
    return st.session_state["bundle"]


def banner():
    b = get()
    if b["synthetic"]:
        st.warning("⚠️ **Demonstration mode — SYNTHETIC sample data.** These numbers are generated for testing the "
                   "pipeline and are *not* AGMARKNET/IMD observations. Upload real CSVs in the sidebar for real analysis.")
    else:
        st.caption(f"Data source: {b['source']}")
