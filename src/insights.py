"""Evidence-based insight & recommendation generation. Each insight cites its numbers;
nothing is emitted unless its threshold is met by the data."""
from __future__ import annotations
import pandas as pd
from .statistical_analysis import seasonal_profile


def market_spread(df: pd.DataFrame, commodity: str, window_days: int = 7) -> pd.DataFrame:
    d = df[df["commodity"] == commodity]
    if d.empty:
        return d
    recent = d[d["date"] > d["date"].max() - pd.Timedelta(days=window_days)]
    last = recent.sort_values("date").groupby("market").tail(1)
    out = last[["market", "district", "date", "modal_price", "min_price", "max_price", "arrivals_tonnes"]].copy()
    med = out["modal_price"].median()
    out["vs_median_%"] = (out["modal_price"] / med - 1) * 100
    return out.sort_values("modal_price", ascending=False).reset_index(drop=True).round({"modal_price": 1, "vs_median_%": 1})


def generate(df: pd.DataFrame, latest: pd.DataFrame, ranking: pd.DataFrame) -> list[dict]:
    ins = []
    for _, r in latest.iterrows():
        if r["arrival_ratio"] >= 1.3 and r["price_change_14d_%"] <= -10:
            ins.append({"type": "Surplus alert", "level": "High",
                        "text": f"{r['commodity']} in {r['market']}: arrivals are {r['arrival_ratio']:.1f}× the "
                                f"seasonal average while prices fell {r['price_change_14d_%']:.1f}% in 14 days "
                                f"(as of {r['date']:%d %b %Y}).",
                        "action": "Farmers: consider staggering harvest/dispatch or alternative markets. "
                                  "Vendors: a buying opportunity; plan cold storage or processing to avoid spoilage."})
    vol = latest.groupby(["commodity", "market"])["vol30"].last().dropna()
    for com, s in vol.groupby(level=0):
        if len(s) >= 3:
            top, med = s.idxmax()[1], s.median()
            if s.max() > 1.5 * med:
                ins.append({"type": "Volatility", "level": "Moderate",
                            "text": f"{com} prices in {top} are {s.max() / med:.1f}× more volatile (30-day) than "
                                    f"the median of other markets.",
                            "action": "Use shorter-term contracts or split sales over several days in this market."})
    # Latest quote per market inside the last 7 days of each commodity (same table market_spread builds),
    # computed in one grouped pass instead of filtering the whole frame once per commodity.
    d = df[["commodity", "market", "date", "modal_price"]]
    dmax = d["date"].groupby(d["commodity"]).transform("max")
    last = d[d["date"] > dmax - pd.Timedelta(days=7)].sort_values("date").groupby(["commodity", "market"]).tail(1)
    if not last.empty:
        mx = last.groupby("commodity")["modal_price"].transform("max")
        mn = last.groupby("commodity")["modal_price"].transform("min")
        cnt = last.groupby("commodity")["modal_price"].transform("size")
        ok = (cnt >= 2) & (mx / mn - 1 >= 0.15)
        hi_rows = last[ok & (last["modal_price"] == mx)]
        lo_rows = last[ok & (last["modal_price"] == mn)]
        for hi, lo in zip(hi_rows.itertuples(), lo_rows.itertuples()):
            gap = (hi.modal_price / lo.modal_price - 1) * 100
            ins.append({"type": "Market opportunity", "level": "Info",
                        "text": f"{hi.commodity}: {hi.market} (₹{hi.modal_price:,.0f}/q) is {gap:.0f}% above "
                                f"{lo.market} (₹{lo.modal_price:,.0f}/q) in the latest week.",
                        "action": f"Sellers near {lo.market} may get better prices in {hi.market} "
                                  "if transport + commission cost is below the gap (not included here)."})
    if df["date"].dt.year.nunique() >= 2:
        sp = seasonal_profile(df)
        nm = (df["date"].max() + pd.DateOffset(months=1)).month
        for _, r in sp[(sp["month"] == nm) & (sp["modal_price_index"] <= 0.85)].iterrows():
            ins.append({"type": "Seasonal pattern", "level": "Moderate",
                        "text": f"{r['commodity']} prices are typically {(1 - r['modal_price_index']) * 100:.0f}% "
                                f"below their annual average in {pd.Timestamp(2000, nm, 1):%B}.",
                        "action": "Plan storage/processing capacity and avoid adding supply in this window."})
    order = {"High": 0, "Moderate": 1, "Info": 2}
    return sorted(ins, key=lambda x: order[x["level"]])
