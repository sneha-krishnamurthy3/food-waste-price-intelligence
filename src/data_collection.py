"""Data collection: AGMARKNET CSV import, data.gov.in API, and labelled synthetic sample data.

Real-data rule: nothing in this module fabricates observations and labels them as
government data. Synthetic rows always carry source == "SYNTHETIC_SAMPLE".
"""
from __future__ import annotations
import os
import io
import numpy as np
import pandas as pd
from .config import DATA_RAW, DATA_SAMPLE, PRICE_COLS

SYNTHETIC = "SYNTHETIC_SAMPLE"

# Column names as they appear in AGMARKNET / data.gov.in exports -> canonical
COLUMN_MAP = {
    "price date": "date", "arrival_date": "date", "arrival date": "date", "reported date": "date", "date": "date",
    "state": "state", "state name": "state",
    "district": "district", "district name": "district",
    "market": "market", "market name": "market",
    "commodity": "commodity", "variety": "variety",
    "min price (rs./quintal)": "min_price", "min_price": "min_price", "min price": "min_price",
    "max price (rs./quintal)": "max_price", "max_price": "max_price", "max price": "max_price",
    "modal price (rs./quintal)": "modal_price", "modal_price": "modal_price", "modal price": "modal_price",
    "arrivals (tonnes)": "arrivals_tonnes", "arrivals": "arrivals_tonnes", "arrivals_tonnes": "arrivals_tonnes",
    "rainfall_mm": "rainfall_mm", "rainfall": "rainfall_mm", "actual rainfall (mm)": "rainfall_mm",
}


def standardise_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns={c: COLUMN_MAP.get(c.strip().lower(), c.strip().lower()) for c in df.columns})
    return df.loc[:, ~df.columns.duplicated()]


def _read_table(file) -> pd.DataFrame:
    """CSV, or AGMARKNET 'Excel' export (real .xlsx, or an HTML table saved as .xls)."""
    name = str(getattr(file, "name", file)).lower()
    if name.endswith((".xls", ".xlsx")):
        try:
            return pd.read_excel(file)
        except Exception:
            if hasattr(file, "seek"):
                file.seek(0)
            return pd.read_html(file)[0]
    return pd.read_csv(file)


def read_price_csv(file, source_label: str = "AGMARKNET_UPLOAD") -> pd.DataFrame:
    """Read an AGMARKNET-style price/arrival table (path or uploaded file-like; csv/xls/xlsx)."""
    df = standardise_columns(_read_table(file))
    missing = {"date", "market", "commodity", "modal_price"} - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}. Found: {list(df.columns)}")
    for c in PRICE_COLS:
        if c not in df.columns:
            df[c] = np.nan
    if df["source"].isna().all():
        df["source"] = source_label
    return df[PRICE_COLS]


def read_rain_csv(file, source_label: str = "IMD_UPLOAD") -> pd.DataFrame:
    df = standardise_columns(_read_table(file))
    if not {"date", "district", "rainfall_mm"} <= set(df.columns):
        raise ValueError("Rainfall CSV needs columns: date, district, rainfall_mm")
    if "source" not in df.columns:
        df["source"] = source_label
    return df[["date", "district", "rainfall_mm", "source"]]


def read_arrivals_csv(file, source_label: str = "ARRIVALS") -> pd.DataFrame:
    """Read a district-level arrivals file: date, district, commodity, arrivals_tonnes (tonnes/day)."""
    df = standardise_columns(_read_table(file))
    need = {"date", "district", "commodity", "arrivals_tonnes"}
    if not need <= set(df.columns):
        raise ValueError(f"Arrivals CSV needs columns: {sorted(need)}. Found: {list(df.columns)}")
    if "source" not in df.columns:
        df["source"] = source_label
    return df[["date", "district", "commodity", "arrivals_tonnes", "source"]]


def attach_arrivals(prices: pd.DataFrame, arrivals: pd.DataFrame) -> pd.DataFrame:
    """Fill ``arrivals_tonnes`` from district-level daily arrivals.

    District arrivals are published as one total for all of a district's markets, so the
    district total is split evenly across the markets that report prices for that
    district x commodity. Rows that already carry arrivals are left untouched.
    """
    if prices.empty or arrivals.empty:
        return prices
    from .config import COMMODITY_ALIASES, DISTRICT_ALIASES
    from .preprocessing import _std_name, parse_dates

    out = prices.copy()
    p_date = parse_dates(out["date"])
    p_dist = _std_name(out["district"].astype(object).fillna("Unknown"), DISTRICT_ALIASES)
    p_com = _std_name(out["commodity"], COMMODITY_ALIASES)
    a = arrivals.copy()
    a["date"] = parse_dates(a["date"])
    a["district"] = _std_name(a["district"].astype(object).fillna("Unknown"), DISTRICT_ALIASES)
    a["commodity"] = _std_name(a["commodity"], COMMODITY_ALIASES)
    a["arrivals_tonnes"] = pd.to_numeric(a["arrivals_tonnes"], errors="coerce")

    n_markets = (pd.DataFrame({"district": p_dist, "commodity": p_com, "market": out["market"].to_numpy()})
                 .groupby(["district", "commodity"])["market"].nunique().rename("n_markets"))
    a = a.join(n_markets, on=["district", "commodity"])
    a = a[a["n_markets"].notna() & (a["n_markets"] > 0)]
    if a.empty:
        return out
    lookup = (a.assign(per_market=a["arrivals_tonnes"] / a["n_markets"])
               .drop_duplicates(["date", "district", "commodity"], keep="last")
               .set_index(["date", "district", "commodity"])["per_market"])
    key = pd.MultiIndex.from_arrays([p_date, p_dist, p_com])
    fill_values = lookup.reindex(key).to_numpy(dtype=float)

    existing = pd.to_numeric(out["arrivals_tonnes"], errors="coerce").to_numpy(dtype=float, copy=True)
    fill = np.isnan(existing) & np.isfinite(fill_values)
    existing[fill] = fill_values[fill]
    out["arrivals_tonnes"] = existing
    return out


def fetch_datagov_prices(api_key: str | None = None, state: str = "Karnataka",
                         commodity: str | None = None, limit: int = 1000) -> pd.DataFrame:
    """Fetch the *current-day* AGMARKNET mandi price feed from data.gov.in.

    Resource: 'Current Daily Price of Various Commodities from Various Markets (Mandi)'
    https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi
    Requires a free API key (env DATA_GOV_IN_API_KEY). The feed only holds the latest
    day, so run it daily and append snapshots to data/raw to build history.
    """
    import requests
    api_key = api_key or os.getenv("DATA_GOV_IN_API_KEY") or "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
    url = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
    params = {"api-key": api_key, "format": "json", "limit": limit, "filters[state]": state}
    if commodity:
        params["filters[commodity]"] = commodity
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    r = requests.get(url, params=params, headers=headers, timeout=30)
    r.raise_for_status()
    df = pd.DataFrame(r.json().get("records", []))
    if df.empty:
        return pd.DataFrame(columns=PRICE_COLS)
    df = standardise_columns(df)
    df["source"] = "DATA.GOV.IN_AGMARKNET_API"
    for c in PRICE_COLS:
        if c not in df.columns:
            df[c] = np.nan
    return df[PRICE_COLS]


def has_raw_prices() -> bool:
    return any((f.suffix.lower() in (".csv", ".xls", ".xlsx") or f.name.lower().endswith(".csv.gz"))
               and "rain" not in f.name.lower() and "arrival" not in f.name.lower()
               for f in DATA_RAW.iterdir())


def save_snapshot(df: pd.DataFrame) -> str:
    path = DATA_RAW / f"datagov_snapshot_{pd.Timestamp.today():%Y%m%d}.csv"
    df.to_csv(path, index=False)
    return str(path)


def load_raw_folder() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load every real data file placed in data/raw.

    *arrival* files are district-level daily arrivals (date, district, commodity, arrivals_tonnes)
    and are merged into the prices' ``arrivals_tonnes`` column.
    *rain* files are district rainfall. Everything else is read as a price file.
    Plain .csv, gzipped .csv.gz, .xls and .xlsx are accepted.
    """
    prices, rain, arrivals = [], [], []
    files = sorted(f for f in DATA_RAW.iterdir()
                   if f.suffix.lower() in (".csv", ".xls", ".xlsx") or f.name.lower().endswith(".csv.gz"))
    for p in files:
        name = p.name.lower()
        if "rain" in name:
            rain.append(read_rain_csv(p, f"IMD:{p.name}"))
        elif "arrival" in name:
            arrivals.append(read_arrivals_csv(p))
        else:
            prices.append(read_price_csv(p, f"RAW:{p.name}"))
    cat = lambda xs, cols: pd.concat(xs, ignore_index=True) if xs else pd.DataFrame(columns=cols)
    price_df = cat(prices, PRICE_COLS)
    if arrivals and not price_df.empty:
        price_df = attach_arrivals(price_df, pd.concat(arrivals, ignore_index=True))
    return price_df, cat(rain, ["date", "district", "rainfall_mm", "source"])


# ---------------------------------------------------------------- synthetic sample
MARKETS = {  # market -> (district, price factor, arrival scale)
    "Bengaluru": ("Bengaluru Urban", 1.08, 2.2), "Kolar": ("Kolar", 0.95, 1.6),
    "Mysuru": ("Mysuru", 1.00, 1.0), "Hubballi": ("Dharwad", 1.03, 0.9),
    "Belagavi": ("Belagavi", 0.98, 0.8), "Chikkaballapur": ("Chikkaballapur", 0.93, 1.1),
}
COMMODITIES = {  # commodity -> (base price ₹/q, base arrivals t, seasonal amp, peak day-of-year, elasticity)
    "Tomato": (1800, 90, 0.45, 60, 1.3), "Onion": (2200, 110, 0.35, 330, 1.0),
    "Potato": (1900, 80, 0.20, 40, 0.7), "Cabbage": (1100, 40, 0.30, 20, 1.1),
    "Carrot": (2500, 25, 0.25, 15, 0.9), "Beans": (3500, 20, 0.30, 300, 1.0),
    "Green Chilli": (3200, 22, 0.35, 250, 1.2),
}


def generate_sample_data(start="2023-01-01", end="2025-12-31", seed=42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Synthetic, clearly labelled demo data. NOT government data."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, end, freq="D")
    doy = dates.day_of_year.values
    n = len(dates)
    rain_rows, rain_by_d = [], {}
    for mkt, (dist, _, _) in MARKETS.items():
        monsoon = np.exp(-((doy - 215) / 45.0) ** 2)  # Jun–Sep peak
        wet = rng.random(n) < (0.08 + 0.6 * monsoon)
        r = np.where(wet, rng.gamma(1.3, 4 + 14 * monsoon), 0.0)
        r[rng.random(n) < 0.004] += rng.uniform(60, 140)  # rare extreme events
        rain_by_d[dist] = r
        rain_rows.append(pd.DataFrame({"date": dates, "district": dist, "rainfall_mm": r.round(1)}))
    rain = pd.concat(rain_rows, ignore_index=True)
    rain["source"] = SYNTHETIC

    rows = []
    for com, (bp, ba, amp, peak, el) in COMMODITIES.items():
        common = np.cumsum(rng.normal(0, 0.012, n))  # statewide price drift
        common -= np.convolve(common, np.ones(90) / 90, mode="same")
        for mkt, (dist, pf, ascale) in MARKETS.items():
            season = 1 + amp * np.cos(2 * np.pi * (doy - peak) / 365)
            glut = np.ones(n)
            for s in rng.choice(n - 30, size=3, replace=False):  # glut episodes
                glut[s:s + rng.integers(10, 25)] *= rng.uniform(1.5, 2.1)
            heavy = pd.Series(rain_by_d[dist]).rolling(5, min_periods=1).sum().values
            disrupt = np.clip(1 - heavy / 400, 0.6, 1)
            arr = ba * ascale * season * glut * disrupt * rng.lognormal(0, 0.18, n)
            expected = ba * ascale * season
            noise = np.zeros(n)
            for i in range(1, n):
                noise[i] = 0.85 * noise[i - 1] + rng.normal(0, 0.04)
            price = bp * pf * (arr / expected) ** (-el * 0.6) * season ** (-el) * np.exp(common + noise)
            spread = rng.uniform(0.10, 0.25, n)
            df = pd.DataFrame({
                "date": dates, "state": "Karnataka", "district": dist, "market": mkt,
                "commodity": com, "variety": "Local",
                "min_price": (price * (1 - spread)).round(0), "max_price": (price * (1 + spread)).round(0),
                "modal_price": price.round(0), "arrivals_tonnes": arr.round(1), "source": SYNTHETIC})
            rows.append(df[rng.random(n) > 0.12])  # markets do not report every day
    prices = pd.concat(rows, ignore_index=True)
    # inject a few data-quality problems so the cleaning pipeline is exercised
    idx = rng.choice(len(prices), 40, replace=False)
    prices.loc[idx[:10], "modal_price"] = np.nan
    prices.loc[idx[10:15], "modal_price"] = 0
    prices.loc[idx[15:20], "commodity"] = prices.loc[idx[15:20], "commodity"].str.lower() + " "
    prices = pd.concat([prices, prices.iloc[idx[20:40]]], ignore_index=True)  # duplicates
    return prices, rain


def ensure_sample_files() -> None:
    DATA_SAMPLE.mkdir(parents=True, exist_ok=True)
    p, r = DATA_SAMPLE / "SYNTHETIC_sample_prices.csv", DATA_SAMPLE / "SYNTHETIC_sample_rainfall.csv"
    if not p.exists() or not r.exists():
        prices, rain = generate_sample_data()
        prices.to_csv(p, index=False)
        rain.to_csv(r, index=False)


def load_sample() -> tuple[pd.DataFrame, pd.DataFrame]:
    ensure_sample_files()
    return (pd.read_csv(DATA_SAMPLE / "SYNTHETIC_sample_prices.csv"),
            pd.read_csv(DATA_SAMPLE / "SYNTHETIC_sample_rainfall.csv"))
