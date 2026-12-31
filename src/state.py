"""Shared app state: loading, cleaning and risk indicators (cached in memory and on disk).

All heavy steps are cached by a content fingerprint of the raw data files (identical in every clone):
* interacting with the app reuses everything (no reload, no DataFrame re-hashing);
* a cold start reads the pre-built disk cache (data/processed/app_cache) when it is up to date;
* when a raw data file changes, the fingerprint changes and the cache rebuilds automatically.

The cache stores repeated text columns as categoricals and numeric columns as float32 so the full
dataset fits comfortably in memory on small free-tier hosts (Streamlit Community Cloud).
"""
from __future__ import annotations

import hashlib
import json
import shutil

import pandas as pd
import streamlit as st

from . import data_collection as dc
from .config import DATA_PROCESSED, DATA_RAW, DEFAULT_WEIGHTS
from .preprocessing import clean_prices, clean_rain
from .risk_scoring import add_score, all_components

CACHE_DIR = DATA_PROCESSED / "app_cache"
CACHE_VERSION = 3   # bump when cleaning / component code / cache layout changes
SQL_VERSION = "sql1"  # bump when sql/*.sql changes (rebuilds the shipped SQLite warehouse)


def data_key() -> str:
    """Content fingerprint of the raw data files (identical on every clone / platform).

    Plain-text CSVs are hashed with LF newlines so a Windows checkout (core.autocrlf=true) and a
    Linux container (Streamlit Cloud) produce the same key for the same committed data.
    """
    files = sorted(p for p in DATA_RAW.iterdir() if p.is_file() and (
        p.suffix.lower() in (".csv", ".xls", ".xlsx") or p.name.lower().endswith(".csv.gz")))
    h = hashlib.md5()
    for f in files:
        h.update(f.name.encode())
        raw = f.read_bytes()
        if f.name.lower().endswith((".csv", ".xls", ".xlsx")):
            raw = raw.replace(b"\r\n", b"\n")
        h.update(hashlib.md5(raw).digest())
    return h.hexdigest()[:16] + f"-v{CACHE_VERSION}"


def warehouse_key() -> str:
    """Key for the SQLite warehouse shipped next to the app cache."""
    return f"{data_key()}-{SQL_VERSION}"


def _compact(df: pd.DataFrame) -> pd.DataFrame:
    """Shrink a frame for storage / memory: float64 -> float32, repeated text -> categorical."""
    out = df.copy()
    for c in out.select_dtypes(include="float64").columns:
        out[c] = out[c].astype("float32")
    for c in out.select_dtypes(include=["object", "string"]).columns:
        out[c] = out[c].astype("category")
    return out


def _read_cache(key: str):
    meta = CACHE_DIR / "meta.json"
    try:
        if not meta.exists():
            return None
        m = json.loads(meta.read_text(encoding="utf-8"))
        if m.get("key") != key:
            return None
        def read(name: str) -> pd.DataFrame:
            frame = pd.read_parquet(CACHE_DIR / name)
            try:  # Arrow keeps decompression buffers cached; hand them back before reading the next file
                import pyarrow as pa
                pa.default_memory_pool().release_unused()
            except Exception:
                pass
            return frame

        # Largest file first: releasing Arrow's buffers after each read keeps the peak low.
        comp = read("components.parquet")
        rain = read("rain.parquet")
        prices = read("prices.parquet")
        return prices, rain, comp, m["report"], m["source"]
    except Exception:
        return None


def _write_cache(key: str, prices, rain, comp, report, source) -> None:
    try:
        tmp = CACHE_DIR.with_name(CACHE_DIR.name + "_tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True, exist_ok=True)
        _compact(prices).to_parquet(tmp / "prices.parquet", index=False)
        _compact(rain).to_parquet(tmp / "rain.parquet", index=False)
        _compact(comp).to_parquet(tmp / "components.parquet", index=False)
        (tmp / "meta.json").write_text(json.dumps({"key": key, "report": report, "source": source}), encoding="utf-8")
        # Move the four data files into place one by one (meta.json last) and keep the shipped SQL
        # warehouse files that live in the same folder.
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("prices.parquet", "rain.parquet", "components.parquet", "meta.json"):
            (tmp / name).replace(CACHE_DIR / name)
        shutil.rmtree(tmp, ignore_errors=True)
    except Exception:
        pass  # the cache is an optimisation only - never break the app if writing fails


def build(key: str | None = None):
    """Load cleaned data + (weight-free) risk components, computing and caching them if needed.

    Returns (prices, rain, comp, report, source); comp has no risk_score column yet
    (see risk_scoring.add_score / score_values).
    """
    key = key or data_key()
    hit = _read_cache(key)
    if hit is not None:
        return hit
    rp, rr = dc.load_raw_folder()
    prices, report = clean_prices(rp)
    rain = clean_rain(rr)
    source = "data/raw: " + ", ".join(sorted(rp["source"].dropna().unique())[:5])
    comp = all_components(prices, rain, DEFAULT_WEIGHTS).drop(columns=["risk_score"])
    _write_cache(key, prices, rain, comp, report, source)
    return prices, rain, comp, report, source


@st.cache_resource(show_spinner="Loading data & risk indicators…")
def _cached(key: str):
    return build(key)


def load_data() -> dict:
    prices, rain, comp, report, source = _cached(data_key())
    return {"prices": prices, "rain": rain, "comp": comp, "report": report, "source": source}


def weighted_components(comp: pd.DataFrame, weights: dict) -> pd.DataFrame:
    """Return a copy of comp with the risk_score column for the given weights."""
    return add_score(comp, weights)


# ---- synthetic fallback (used when data/raw has no price files: fresh clone / tests)
@st.cache_data(show_spinner="Cleaning data…")
def prepare(raw_prices: pd.DataFrame, raw_rain: pd.DataFrame):
    prices, report = clean_prices(raw_prices)
    return prices, clean_rain(raw_rain), report


@st.cache_data(show_spinner="Computing risk indicators…")
def risk_components_raw(prices: pd.DataFrame, rain: pd.DataFrame, weights: tuple):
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
