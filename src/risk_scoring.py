"""Transparent potential surplus / wastage-RISK proxy.

This is an analytical indicator built from market signals. It is NOT a measurement
of actual food waste. Every component is scaled to 0–1:

  arrival_anomaly = clip((A14 / Ā_month − 1) / 0.8, 0, 1)   A14 = 14-day mean arrivals,
                                                              Ā_month = historical mean for that calendar month
  price_decline   = √( clip(−ΔP14/0.30,0,1) · clip(−G90/0.30,0,1) )   ΔP14 = 14-day % change in modal price,
                                                              G90 = gap to trailing 90-day median (both must be negative,
                                                              so a fall back from a spike is not counted as surplus)
  volatility      = percentile rank of 30-day std of daily log returns within the series' own history
  seasonal        = share of past years in which next month's mean price was ≥3% below this month's
  weather         = clip(z(R14) / 3, 0, 1)                   R14 = 14-day district rainfall, z vs same month
                                                              (heavy rain raises handling/spoilage risk for perishables)

  score = Σ wᵢ·cᵢ / Σ wᵢ  (over components that are available)
  Low < 0.33 ≤ Moderate < 0.60 ≤ High
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from .config import DEFAULT_WEIGHTS, RISK_BANDS
from .preprocessing import daily_series

COMPONENTS = list(DEFAULT_WEIGHTS)
LABELS = {"arrival_anomaly": "Arrivals above seasonal normal", "price_decline": "Falling prices",
          "volatility": "Price volatility", "seasonal": "Seasonal decline tendency",
          "weather": "Heavy rainfall"}


def categorise(score: float) -> str:
    for k, (lo, hi) in RISK_BANDS.items():
        if lo <= score < hi:
            return k
    return "Low"


def _seasonal_decline_prob(p: pd.Series) -> pd.Series:
    """For each day: share of past years in which next calendar month's mean price was >=3% lower."""
    keys = p.index.year.to_numpy() * 12 + p.index.month.to_numpy() - 1
    m = pd.Series(p.to_numpy(dtype=float)).groupby(keys).mean().dropna()
    if m.empty:
        return pd.Series(np.nan, index=p.index)
    nxt = m.reindex(m.index.to_numpy() + 1).to_numpy()
    falls = (nxt < m.to_numpy() * 0.97) & ~np.isnan(nxt)
    prob = pd.Series(falls.astype(float)).groupby((m.index.to_numpy() % 12) + 1).mean()
    return pd.Series(pd.Series(p.index.month.to_numpy()).map(prob).to_numpy(), index=p.index)


def components(ts: pd.DataFrame, rain: pd.Series | None = None) -> pd.DataFrame:
    """Build the component table for one commodity x market daily series (fast, numpy-based)."""
    idx = ts.index
    month = idx.month
    p = ts["modal_price"].ffill(limit=7)
    a14 = ts["arrivals_tonnes"].replace(0, np.nan).rolling(14, min_periods=5).mean()
    base = a14.groupby(month).transform("mean")
    ratio = (a14 / base).to_numpy(dtype=float)
    p14 = (p / p.shift(14) - 1) * 100
    pnorm = (p / p.rolling(90, min_periods=30).median() - 1) * 100
    decline = np.sqrt(np.clip(-p14.to_numpy(dtype=float) / 30, 0, 1) * np.clip(-pnorm.to_numpy(dtype=float) / 30, 0, 1))
    vol = np.log(p).diff().rolling(30, min_periods=15).std()
    data = {
        "modal_price": ts["modal_price"].to_numpy(dtype=float),
        "arrival_ratio": ratio,
        "arrival_anomaly": np.clip((ratio - 1) / 0.8, 0, 1),
        "price_change_14d_%": p14.to_numpy(dtype=float),
        "price_vs_norm_%": pnorm.to_numpy(dtype=float),
        "price_decline": decline,
        "vol30": vol.to_numpy(dtype=float),
        "volatility": vol.rank(pct=True).to_numpy(dtype=float),
        "seasonal": (_seasonal_decline_prob(p) if p.notna().sum() > 400 else pd.Series(np.nan, index=idx)).to_numpy(dtype=float),
    }
    if rain is not None and rain.notna().sum() > 365:
        r14 = rain.reindex(idx).rolling(14, min_periods=7).sum()
        mm = r14.groupby(month)
        z = (r14 - mm.transform("mean")) / mm.transform("std")
        data["rain14_mm"] = r14.to_numpy(dtype=float)
        data["weather"] = np.clip(z.to_numpy(dtype=float) / 3, 0, 1)
    else:
        data["rain14_mm"] = np.nan
        data["weather"] = np.nan
    return pd.DataFrame(data, index=idx)


def score(comp: pd.DataFrame, weights: dict | None = None) -> pd.Series:
    w = pd.Series(weights or DEFAULT_WEIGHTS)
    c = comp[COMPONENTS]
    num = (c * w).sum(axis=1, min_count=1)
    den = c.notna().mul(w).sum(axis=1)
    return (num / den.replace(0, np.nan)).clip(0, 1)


def score_values(comp: pd.DataFrame, weights: dict | None = None):
    """Weighted risk score (0-1) for every row of comp, as a numpy array (no copy of comp).

    Components that are unavailable (NaN) for a row are skipped and the remaining weights re-normalised.
    """
    w = pd.Series(weights or DEFAULT_WEIGHTS)
    cols = list(w.index)
    # float32 keeps the temporary arrays small (important on free-tier hosts with little RAM)
    x = comp[cols].to_numpy(dtype=np.float32, copy=True)
    wv = w.to_numpy(dtype=np.float32)
    valid = ~np.isnan(x)
    np.nan_to_num(x, copy=False, nan=0.0)
    num = x @ wv
    den = valid.astype(np.float32) @ wv
    den[den == 0] = np.nan
    return np.clip(num / den, 0, 1)


def add_score(comp: pd.DataFrame, weights: dict | None = None) -> pd.DataFrame:
    """Return comp with a ``risk_score`` column for the given weights (vectorised over all rows)."""
    out = comp.copy()
    out["risk_score"] = score_values(comp, weights)
    return out


def explain(row: pd.Series) -> str:
    parts = []
    if row.get("arrival_anomaly", 0) >= 0.25:
        parts.append(f"arrivals {row['arrival_ratio']:.1f}× the seasonal normal")
    if row.get("price_decline", 0) >= 0.25:
        parts.append(f"price {row['price_change_14d_%']:+.1f}% over 14 days and {row['price_vs_norm_%']:+.1f}% vs 90-day norm")
    if row.get("volatility", 0) >= 0.75:
        parts.append(f"volatility in top {100 - row['volatility'] * 100:.0f}% of its history")
    if row.get("seasonal", 0) >= 0.5:
        parts.append(f"prices fell next month in {row['seasonal'] * 100:.0f}% of past years")
    if row.get("weather", 0) >= 0.3:
        parts.append(f"{row['rain14_mm']:.0f} mm rain in 14 days (above normal)")
    return "; ".join(parts) if parts else "No strong surplus signals."


def all_components(df: pd.DataFrame, rain_df: pd.DataFrame | None, weights: dict | None = None) -> pd.DataFrame:
    """Daily components + score for every commodity × market pair (long format).

    Daily price/arrival series are aggregated once for the whole frame; each pair is then reindexed to
    its calendar days and passed through ``components``. The weighted score is computed vectorised over
    the concatenated table (much faster than scoring pair by pair).
    """
    frames = []
    rain_by_district: dict = {}
    if rain_df is not None and not rain_df.empty:
        for dist, rg in rain_df.groupby("district"):
            rain_by_district[dist] = rg.set_index("date")["rainfall_mm"].asfreq("D")
    d = df[["commodity", "market", "district", "date", "modal_price", "arrivals_tonnes"]].copy()
    w = d["arrivals_tonnes"].fillna(1)
    d["_pw"] = d["modal_price"] * w
    d["_w"] = w
    agg = d.groupby(["commodity", "market", "date"]).agg(pw=("_pw", "sum"), w=("_w", "sum"),
                                                         arr=("arrivals_tonnes", "sum"))
    agg["price"] = agg["pw"] / agg["w"]
    dist_first = d.groupby(["commodity", "market"])["district"].first()
    for (com, mkt), s in agg.groupby(level=["commodity", "market"]):
        s = s.droplevel(["commodity", "market"])
        idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
        s = s.reindex(idx)
        ts = pd.DataFrame({"modal_price": s["price"].to_numpy(), "arrivals_tonnes": s["arr"].to_numpy()}, index=idx)
        if ts["modal_price"].notna().sum() < 30:
            continue
        r = rain_by_district.get(dist_first.get((com, mkt)))
        c = components(ts, r)
        c["commodity"] = com
        c["market"] = mkt
        frames.append(c)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames).rename_axis("date").reset_index()
    out.insert(len(out.columns) - 2, "risk_score", add_score(out, weights)["risk_score"].to_numpy())
    return out


def latest_risk(comp: pd.DataFrame) -> pd.DataFrame:
    """Most recent observed day per pair, with category and explanation (empty-safe)."""
    need = {"date", "commodity", "market", "modal_price", "risk_score"}
    if comp.empty or not need <= set(comp.columns):
        return pd.DataFrame(columns=["date", "commodity", "market", "risk_score", "risk_category", "explanation"])
    obs = comp.dropna(subset=["modal_price", "risk_score"])
    # newest row per pair without sorting all 2.8M rows
    last = obs.loc[obs.groupby(["commodity", "market"], observed=True)["date"].idxmax()].copy()
    last["risk_category"] = last["risk_score"].apply(categorise)
    last["explanation"] = last.apply(explain, axis=1)
    return last.sort_values("risk_score", ascending=False).reset_index(drop=True)


def commodity_ranking(latest: pd.DataFrame) -> pd.DataFrame:
    g = latest.groupby("commodity")
    out = g[COMPONENTS + ["risk_score"]].mean()
    out["markets_high_risk"] = g["risk_category"].apply(lambda s: (s == "High").sum())
    out["markets"] = g.size()
    out["risk_category"] = out["risk_score"].apply(categorise)
    out["top_factor"] = out[COMPONENTS].idxmax(axis=1).map(LABELS)
    return out.sort_values("risk_score", ascending=False).round(3).reset_index()


def validate(comp: pd.DataFrame, horizon: int = 14) -> pd.DataFrame:
    """Back-check whether each risk category is followed by surplus conditions over the next `horizon` days:
    - fwd price vs norm: mean price over t+1..t+h relative to the trailing 90-day median at t (negative = depressed)
    - fwd arrival ratio: mean arrivals/seasonal-normal over t+1..t+h (>1 = continued glut)
    - 30d price change: shows the usual post-glut rebound (mean reversion)."""
    frames = []
    for _, g in comp.sort_values("date").groupby(["commodity", "market"]):
        p = g["modal_price"].ffill()
        norm = p.rolling(90, min_periods=30).median()
        fwd = p[::-1].rolling(horizon, min_periods=5).mean()[::-1].shift(-1)
        fa = g["arrival_ratio"][::-1].rolling(horizon, min_periods=5).mean()[::-1].shift(-1)
        frames.append(pd.DataFrame({"risk_score": g["risk_score"], "fwd_price_vs_norm_%": (fwd / norm - 1) * 100,
                                    "fwd_arrival_ratio": fa, "price_change_next_30d_%": (p.shift(-30) / p - 1) * 100}))
    c = pd.concat(frames).dropna()
    c["risk_category"] = c["risk_score"].apply(categorise)
    out = c.groupby("risk_category").agg(Days=("risk_score", "size"), **{
        f"Avg price in next {horizon} days vs normal (%)": ("fwd_price_vs_norm_%", "mean"),
        f"Arrivals in next {horizon} days vs normal (x)": ("fwd_arrival_ratio", "mean"),
        "Price change in the following 30 days (%)": ("price_change_next_30d_%", "mean")})
    out = out.reindex(list(RISK_BANDS)).round(2).reset_index()
    return out.rename(columns={"risk_category": "Risk level"})
