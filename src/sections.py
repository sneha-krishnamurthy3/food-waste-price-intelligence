"""Tab sections for the Overview page and the commodity-section pages.

Every function receives the session context ``b`` (see ``state.get()``) - optionally
narrowed to one commodity section (prices / comp filtered) - and renders directly into
the Streamlit tab container that is currently active. The pages themselves are thin:
they set the title, the tabs and delegate to these functions.
"""
from __future__ import annotations

import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

from . import sql_store
from . import state
from .config import MIN_FORECAST_OBS, RISK_COLOURS
from .eda import monthly_trend, price_vs_arrivals, with_rain
from .forecasting import MODELS, evaluate, forecast
from .insights import generate, market_spread
from .preprocessing import daily_series
from .risk_scoring import COMPONENTS, LABELS, commodity_ranking, latest_risk, validate
from .risk_scoring import __doc__ as METHOD
from .statistical_analysis import (STAT_HELP, add_rolling, change_metrics, correlation_table, detect_anomalies,
                                   seasonal_profile, summary_stats)
from .visualisations import forecast_chart, heatmap, palette, price_with_ma, risk_bar, style

# Plain-language names for the risk score's five signals
SHORT = {"arrival_anomaly": "Arrivals above normal", "price_decline": "Falling prices",
         "volatility": "Price volatility", "seasonal": "Seasonal decline", "weather": "Heavy rainfall"}
RANK_COLS = {"commodity": "Commodity", **{k: SHORT[k] for k in COMPONENTS}, "risk_score": "Risk score",
             "risk_category": "Risk level", "top_factor": "Main reason", "markets_high_risk": "Markets at high risk",
             "markets": "Markets"}
LATEST_COLS = {"commodity": "Commodity", "market": "Market", "date": "As of", "risk_score": "Risk score",
               "risk_category": "Risk level", "arrival_ratio": "Arrivals vs normal (×)",
               "price_change_14d_%": "Price change, 14 days (%)", "explanation": "Why"}
_SQL_CACHE: dict = {}   # (data fingerprint, question) -> result frame (process-wide; cleared when data changes)


@st.cache_data(show_spinner=False, max_entries=8)
def _validate_cached(comp: pd.DataFrame) -> pd.DataFrame:
    """Back-check table (cached - identical comp gives the identical table)."""
    return validate(comp)


def _latest(b: dict) -> pd.DataFrame:
    """Latest-risk table for the current filters, computed once per rerun and reused by every tab."""
    if "_latest_table" not in b:
        comp = b.get("comp")
        b["_latest_table"] = latest_risk(comp) if comp is not None and not comp.empty else pd.DataFrame()
    return b["_latest_table"]


SECTION_GUIDE = """
| Tab | What it answers |
|---|---|
| 🥕 **Commodity Intelligence** | Pick a commodity and a market: price history with moving averages, arrivals, price by market, seasonal pattern and unusual days. |
| ⚠️ **Surplus & Wastage Risk** | Which commodities / markets show early warnings of a surplus (lots of arrivals + falling prices)? Includes the 0–1 risk score and the reasons behind it. |
| 📈 **Price Forecasting** | A 7- or 30-day price forecast for one commodity in one market, with a test on the last 30 days showing how accurate the model is. |
| 🌧️ **Weather & Seasonality** | Which months are usually expensive, how rainfall relates to arrivals and prices, and what followed the heaviest-rain weeks. |
| 🏪 **Market Comparison** | Where is a commodity cheapest vs costliest right now, and how jumpy is each market's price? |
| 💡 **Insights & Recommendations** | Short, rule-based suggestions (e.g. "this market pays more", "stagger harvest") with the numbers behind them. |
"""


def section_overview(b: dict, section: str) -> None:
    """Landing tab of a commodity section: what is moving, the price summary, risk snapshot and a guide to the tabs."""
    from .produce import commodity_summary

    df, comp = b["prices"], b["comp"]
    if df.empty:
        st.info("No data for the current filters.")
        return
    st.caption("A quick tour of this section — then open the tabs above for the detailed analysis.")

    l, r = st.columns([3, 2])
    top = df["commodity"].value_counts().head(8).index
    mt = monthly_trend(df[df["commodity"].isin(top)])
    l.plotly_chart(style(palette(px.line(mt, x="date", y="modal_price", color="commodity",
                                         title="Monthly average modal price — 8 most-traded commodities (₹ per quintal)"))),
                   width="stretch")
    sums = commodity_summary(df)
    movers = sums.dropna(subset=["change_30d_%"]).sort_values("change_30d_%")
    with r:
        st.markdown("**Biggest 30-day price moves**")
        if movers.empty:
            st.caption("Not enough history for a 30-day comparison under the current filters.")
        else:
            sel = pd.concat([movers.tail(3).iloc[::-1], movers.head(3)])
            st.dataframe(sel[["commodity", "avg_price", "change_30d_%"]].rename(columns={
                "commodity": "Commodity", "avg_price": "Avg price (₹/q)", "change_30d_%": "30-day change (%)"}),
                hide_index=True, width="stretch")
            st.caption("Top gainers and losers vs the previous 30 days, under the current filters.")

    st.subheader("Commodity price summary")
    st.dataframe(sums.rename(columns={"commodity": "Commodity", "avg_price": "Avg price (₹/q)", "min_price": "Min (₹/q)",
                                      "max_price": "Max (₹/q)", "markets": "Markets", "rows": "Price records",
                                      "change_30d_%": "30-day change (%)"}),
                 hide_index=True, width="stretch")

    if comp is not None and not comp.empty:
        latest = _latest(b)
        if not latest.empty:
            rank = commodity_ranking(latest).head(6)
            st.subheader("Surplus-risk snapshot (latest)")
            st.dataframe(rank[["commodity", "risk_score", "risk_category", "top_factor"]].rename(columns={
                "commodity": "Commodity", "risk_score": "Risk score (0–1)", "risk_category": "Risk level",
                "top_factor": "Main reason"}), hide_index=True, width="stretch")
            st.caption("An early-warning score, not measured waste. Open the ⚠️ Surplus & Wastage Risk tab for the full "
                       "table, explanations and history.")

    with st.expander("🧭 What each tab gives you"):
        st.markdown(SECTION_GUIDE)


def _risk_explainer() -> str:
    return ("The **surplus-risk score** (0 to 1) is an early-warning indicator: it rises when a lot of produce "
            "arrives in the market while prices are falling, volatile or weaker than usual for the season. "
            "**Low** below 0.33 · **Moderate** 0.33–0.60 · **High** 0.60 and above. "
            "It estimates *risk of surplus / wastage* — it does **not** measure actual food waste.")


# ------------------------------------------------------------------ Overview tab
def dashboard(b: dict) -> None:
    df, comp = b["prices"], b["comp"]
    if df.empty:
        st.info("No data for the current filters.")
        return
    latest = _latest(b) if comp is not None and not comp.empty else None
    rank = commodity_ranking(latest) if latest is not None and not latest.empty else None

    c = st.columns(5, gap="small")
    c[0].metric("Commodities", df["commodity"].nunique())
    c[1].metric("Markets", df["market"].nunique())
    last30 = df[df["date"] > df["date"].max() - pd.Timedelta(days=30)]
    c[2].metric("Avg price (30d)", f"₹{last30['modal_price'].mean():,.0f}/quintal")
    c[3].metric("High-risk pairs", int((latest["risk_category"] == "High").sum()) if latest is not None else 0,
                help="Commodity × market pairs whose latest surplus-risk score is 0.60 or more (read the score as an "
                     "early warning of a possible price crash, not as measured waste).")
    c[4].metric("Latest data", f"{df['date'].max():%d %b %Y}")

    with st.expander("ℹ️ What am I looking at? (plain-language guide)", expanded=False):
        st.markdown("""
This dashboard follows **wholesale (mandi) prices** of fruits, vegetables and other produce in Karnataka and warns
where a **price crash from oversupply (surplus)** may be building up.

| Term | What it means |
|---|---|
| **Modal price** | The most common price a commodity fetched in a market that day, in ₹ per quintal (100 kg). |
| **Arrivals** | How much produce reached the market (in tonnes). More arrivals than usual can push prices down. |
| **Surplus-risk score (0–1)** | An early-warning indicator built from five signals: arrivals above the normal for the season, falling prices, price volatility, the usual seasonal price drop and heavy rainfall. **Low** < 0.33 · **Moderate** 0.33–0.60 · **High** ≥ 0.60. It estimates *risk*, not measured food waste. |
| **Price forecast** | A projection of the next 7 or 30 days' price from past price patterns, tested against simple rules to show whether it is any good. |
| **The tabs above** | **Vegetables / Fruits / Cereals & Others** open the same analysis for that group. **Data & Quality**, **SQL Explorer** and **About the Project** are in this Overview page below. |
""")

    l, r = st.columns([3, 2])
    with l:
        n_opt = st.selectbox("Commodities in the price chart", ["Top 8", "Top 15", "All"], index=0, key="ov_topn",
                             help="With many commodities a single chart gets unreadable; the default shows the "
                                  "8 commodities with the most price records under the current filters.")
        n_top = None if n_opt == "All" else int(n_opt.split()[1])
        keep = df["commodity"].value_counts().head(n_top).index if n_top else df["commodity"].unique()
        mt = monthly_trend(df[df["commodity"].isin(keep)])
        l.plotly_chart(style(palette(px.line(mt, x="date", y="modal_price", color="commodity",
                                             title="Monthly average modal price (₹ per quintal)"))),
                       width="stretch")
    if rank is not None:
        shown = rank.head(12)
        r.plotly_chart(risk_bar(shown, "commodity",
                                title=f"Top {len(shown)} commodities by surplus-risk score"),
                       width="stretch")
    st.caption("Higher bars = stronger warning signs of a possible surplus (price crash). Read the score as a signal, "
               "not as measured wastage.")

    st.subheader("Key market insights")
    ins = generate(df, latest, rank) if latest is not None else []
    for i in ins[:5]:
        (st.error if i["level"] == "High" else st.warning if i["level"] == "Moderate" else st.info)(
            f"**{i['type']}** — {i['text']}")
    if not ins:
        st.write("No insight thresholds are met by the current data.")
    st.download_button("⬇️ Download filtered dataset (CSV)", df.to_csv(index=False), "filtered_market_data.csv",
                       "text/csv")


# ------------------------------------------------------------------ Group tabs
def commodity_intelligence(b: dict) -> None:
    df = b["prices"]
    if df.empty:
        st.info("No data for the current filters.")
        return
    com = st.selectbox("Commodity", sorted(df["commodity"].unique()), key="ci_commodity")
    mk = st.selectbox("Market", ["All markets (arrival-weighted)"] + sorted(df[df["commodity"] == com]["market"].unique()),
                      key="ci_market")
    ts = daily_series(df, com, None if mk.startswith("All") else mk)
    t = add_rolling(ts)
    ch = change_metrics(ts["modal_price"])
    s = summary_stats(df[df["commodity"] == com]).iloc[0]
    st.caption("Pick any commodity and market to see its price history, arrivals, price spread and unusual days.")
    c = st.columns(6)
    c[0].metric("Mean", f"₹{s['mean']:,.0f}", help=STAT_HELP["Mean"])
    c[1].metric("Median", f"₹{s['median']:,.0f}", help=STAT_HELP["Median"])
    c[2].metric("Std dev", f"₹{s['std']:,.0f}", help=STAT_HELP["Std dev"])
    c[3].metric("CV", f"{s['cv_pct']:.1f}%", help=STAT_HELP["CV %"])
    for i, k in enumerate(["weekly_%", "monthly_%"]):
        if k in ch:
            c[4 + i].metric(k.replace("_%", " change"), f"{ch[k]:+.1f}%")
    win = st.radio("Chart window", ["6M", "1Y", "2Y", "All"], index=1, horizontal=True, key="ci_window",
                   help="The full history spans several years; a shorter window keeps the daily price, 7-day and 30-day averages readable.")
    tw = t if win == "All" else t[t.index >= t.index.max() - pd.Timedelta(days={"6M": 183, "1Y": 365, "2Y": 730}[win])]
    st.plotly_chart(price_with_ma(tw, f"{com} — {mk}"), width="stretch")
    st.caption("Dark line = daily modal price · green = 7-day moving average · orange = 30-day moving average "
               "(moving averages smooth day-to-day noise).")
    l, r = st.columns(2)
    l.plotly_chart(style(px.bar(ts.resample("W").sum().reset_index(), x="date", y="arrivals_tonnes",
                                title="Weekly arrivals (tonnes)")), width="stretch")
    pva = price_vs_arrivals(df, com)
    r.plotly_chart(style(px.scatter(pva, x="arrivals_tonnes", y="modal_price", color="market", trendline=None,
                                    title="Arrivals vs price (weekly means)", opacity=0.6)), width="stretch")
    st.caption("Do prices fall when arrivals rise? Each dot is one market-week. Arrivals cover daily district arrivals "
               "merged from the CEDA AGMARKNET mirror (available up to 30 Oct 2025).")
    d = df[df["commodity"] == com]
    l, r = st.columns(2)
    box = px.box(d, x="market", y="modal_price", title="Price distribution by market")
    box.update_xaxes(tickangle=-45)
    l.plotly_chart(style(box, h=460), width="stretch", config={"scrollZoom": True})
    l.caption("Each box summarises the price range in a market: the line inside is the median, the box the middle half "
              "of days, dots are outlier days.")
    sp = seasonal_profile(d)
    r.plotly_chart(style(palette(px.line(sp, x="month", y=["modal_price_index", "arrivals_tonnes_index"], markers=True,
                                        title="Seasonal index (1.0 = annual average)"))), width="stretch")
    r.caption("Above 1.0 = that month is usually more expensive (or arrivals higher) than the annual average.")
    st.subheader("Unusual days (anomaly detection)")
    st.caption("A machine-learning model (Isolation Forest) flags days that look unusual when you consider the "
               "arrival level, 7-day price change and 30-day volatility together. It is compared with a simple "
               "'more than 3 standard deviations' rule. Flags are candidates for review, not confirmed events.")
    an = detect_anomalies(ts)
    fig = palette(px.line(an.reset_index(), x="date", y="modal_price", title="Detected unusual days"))
    pts = an[an["iforest_anomaly"]].reset_index()
    fig.add_scatter(x=pts["date"], y=pts["modal_price"], mode="markers", name="Isolation Forest",
                    marker=dict(color="#c62828", size=8))
    zp = an[an["zscore_anomaly"]].reset_index()
    fig.add_scatter(x=zp["date"], y=zp["modal_price"], mode="markers", name="z-score rule",
                    marker=dict(symbol="x", color="#1565c0"))
    st.plotly_chart(style(fig), width="stretch")
    both = (an["iforest_anomaly"] & an["zscore_anomaly"]).sum()
    st.write(f"Isolation Forest: **{an['iforest_anomaly'].sum()}** flagged days · simple z-score rule: "
             f"**{an['zscore_anomaly'].sum()}** days · both agree on **{both}**.")
    flagged = an[an["iforest_anomaly"]].reset_index()[["date", "modal_price", "arrivals_tonnes", "arr_z", "chg7", "vol30"]].tail(15)
    flagged = flagged.assign(**{c: flagged[c].round(2) for c in flagged.select_dtypes("number").columns})
    st.dataframe(flagged.rename(columns={"date": "Date", "modal_price": "Price (₹/quintal)", "arrivals_tonnes": "Arrivals (t)",
                                         "arr_z": "Arrivals vs normal (z-score)", "chg7": "7-day price change (%)",
                                         "vol30": "30-day volatility (%)"}),
                 width="stretch", hide_index=True)


def surplus_risk(b: dict) -> None:
    comp = b["comp"]
    if comp is None or comp.empty:
        st.warning("Not enough data to compute the risk score for this selection.")
        return
    st.info(_risk_explainer())
    if b["prices"]["arrivals_tonnes"].notna().mean() < 0.5:
        st.warning("Arrival quantities are missing for most rows in this selection, so the arrival-anomaly component is "
                   "skipped and weights are re-normalised. Daily arrivals are merged from the CEDA AGMARKNET mirror "
                   "(district totals, available up to 30 Oct 2025 and for the districts it covers); later dates and the "
                   "data.gov.in live snapshot carry prices only. The arrival component is enabled wherever arrivals exist.")
    latest = _latest(b)
    rank = commodity_ranking(latest)

    st.subheader("Commodity ranking")
    st.caption("Which commodities currently show the strongest surplus warning? Bars are the latest risk score "
               "(0 = calm, 1 = strong warning).")
    st.plotly_chart(risk_bar(rank, "commodity"), width="stretch")
    st.dataframe(rank.rename(columns=RANK_COLS), width="stretch", hide_index=True,
                 column_config={"Risk score": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=1,
                                                                               format="%.2f")})
    st.caption("Factor columns are 0–1 scores (higher = signal stronger) for the five ingredients of the risk score. "
               "'Main reason' is the strongest factor for that commodity.")

    st.subheader("What drives the score?")
    long = rank.melt("commodity", COMPONENTS, "factor", "value")
    long["factor"] = long["factor"].map(SHORT)
    st.plotly_chart(style(px.bar(long, x="commodity", y="value", color="factor", barmode="group",
                                 title="The five signals behind each commodity's score (0–1, average across markets)")),
                    width="stretch")
    st.caption("🟢 Arrivals above normal = more produce than usual for this time of year · Falling prices = prices down "
               "over 14 days and below their 90-day normal · Price volatility = unusually jumpy prices · "
               "Seasonal decline = prices usually fall at this time of year · Heavy rainfall = rain far above normal.")

    st.subheader("Market-level indicators & reasons")
    cat = st.multiselect("Show risk levels", list(RISK_COLOURS), default=list(RISK_COLOURS), key="risk_cat")
    show = latest[latest["risk_category"].isin(cat)][["commodity", "market", "date", "risk_score", "risk_category",
                                                       "arrival_ratio", "price_change_14d_%", "explanation"]]
    num = show.select_dtypes("number").columns
    show = show.assign(**{c: show[c].round(2) for c in num}).rename(columns=LATEST_COLS)
    st.dataframe(show, width="stretch", hide_index=True)
    st.caption("'Arrivals vs normal (×)' — 1.3 means 30% more arrived than the seasonal normal. 'Why' lists the signals "
               "that pushed the score up.")

    alerts = latest[(latest["arrival_ratio"] >= 1.3) & (latest["price_change_14d_%"] <= -10)]
    st.subheader(f"High-arrival + falling-price alerts ({len(alerts)})")
    if len(alerts) == 0:
        st.caption("No market currently has both much higher arrivals than normal and a 10%+ price fall in 14 days.")
    for _, r in alerts.iterrows():
        st.error(f"**{r['commodity']} · {r['market']}** — arrivals {r['arrival_ratio']:.1f}× normal, "
                 f"price {r['price_change_14d_%']:+.1f}% in 14 days, as of {r['date']:%d %b %Y}")

    st.subheader("Historical risk trend")
    c = st.selectbox("Commodity", sorted(comp["commodity"].unique()), key="risk_hist_commodity")
    h = comp[comp["commodity"] == c].set_index("date").groupby("market")["risk_score"].resample("W").mean().reset_index()
    fig = palette(px.line(h, x="date", y="risk_score", color="market", title=f"Weekly average risk score — {c}"))
    fig.add_hline(y=0.6, line_dash="dot", line_color=RISK_COLOURS["High"])
    fig.add_hline(y=0.33, line_dash="dot", line_color=RISK_COLOURS["Moderate"])
    st.plotly_chart(style(fig), width="stretch")
    st.caption("Dotted lines: Moderate (0.33) and High (0.60) thresholds. A score above the red line means the warning "
               "signals were strong that week. Score history exists where arrivals data exists (to Oct 2025).")

    st.subheader("Does the risk score work? (back-check on history)")
    st.caption("We check what happened *after* each risk level. If the score is meaningful, days marked High should be "
               "followed by prices below their normal level and arrivals still above normal over the next 14 days "
               "(a persisting surplus). Over 30 days prices usually recover, so the score is a short-term warning. "
               "This is a consistency check, not proof of food waste.")
    st.dataframe(_validate_cached(comp), hide_index=True, width="stretch")
    st.caption("How to read the table: e.g. a value of −10 in 'Avg price in next 14 days vs normal (%)' for High means "
               "that after High-risk days prices were on average 10% below their 90-day normal. 'Arrivals next 14 days "
               "vs normal (×)' above 1 means more arrivals than usual. Negative price + above-1 arrivals after High = "
               "the signal was followed by the expected surplus.")
    with st.expander("📐 Methodology & formula"):
        st.code(METHOD.strip(), language="text")
        st.write("Current weights:", {LABELS[k]: round(v, 2) for k, v in b["weights"].items()})
    st.download_button("⬇️ Download risk table (CSV)", latest.to_csv(index=False), "risk_latest.csv", "text/csv")


def price_forecasting(b: dict) -> None:
    df = b["prices"]
    if df.empty:
        st.info("No data for the current filters.")
        return
    st.caption("A price forecast projects the next days' price of one commodity in one market using its past price "
               "pattern. Models are trained on older data and tested on the most recent 30 days that were held back, "
               "then compared with simple rules (last value, or last week's pattern).")
    c1, c2, c3 = st.columns(3)
    com = c1.selectbox("Commodity", sorted(df["commodity"].unique()), key="fc_commodity")
    mk = c2.selectbox("Market", sorted(df[df["commodity"] == com]["market"].unique()), key="fc_market")
    hz = c3.radio("Forecast horizon", [7, 30], horizontal=True, format_func=lambda x: f"{x} days", key="fc_horizon",
                  help="How many days ahead to forecast.")
    s = daily_series(df, com, mk)["modal_price"]
    n = s.notna().sum()
    if n < MIN_FORECAST_OBS:
        st.warning(f"Only {n} observations — at least {MIN_FORECAST_OBS} are needed for a reliable forecast.")
        return

    @st.cache_data(show_spinner="Training & testing the forecast models…")
    def run(series, horizon):
        met, preds = evaluate(series, test_days=30)
        best = met.dropna(subset=["MAE"]).sort_values("MAE").iloc[0]["model"]
        err = preds["actual"] - preds[best]
        return met, preds, best, forecast(series, best, horizon, err)

    met, preds, best, fc = run(s, hz)
    choice = st.selectbox("Model used for the future forecast", list(MODELS), index=list(MODELS).index(best),
                          key="fc_model", help="Default = the model with the lowest average error on the hold-out test.")
    if choice != best:
        fc = forecast(s, choice, hz, preds["actual"] - preds[choice])
    hist = s.ffill().iloc[-180:]
    st.plotly_chart(forecast_chart(hist, fc, preds, f"{com} · {mk} — {hz}-day forecast ({choice})"), width="stretch")
    c = st.columns(3)
    c[0].metric("Last price", f"₹{hist.iloc[-1]:,.0f}")
    c[1].metric(f"Forecast day {hz}", f"₹{fc['forecast'].iloc[-1]:,.0f}",
                f"{(fc['forecast'].iloc[-1] / hist.iloc[-1] - 1) * 100:+.1f}%")
    c[2].metric("95% interval (end)", f"₹{fc['lower'].iloc[-1]:,.0f} – ₹{fc['upper'].iloc[-1]:,.0f}",
                help="A likely range: future prices should fall inside it about 95 times out of 100 if the past "
                     "behaviour continues.")
    st.subheader("How good is the forecast? (test on the last 30 days)")
    pretty = met.rename(columns={"model": "Model", "MAE": "Avg error (₹/quintal)",
                                 "RMSE": "Error, bigger misses weigh more (₹)", "MAPE_%": "Avg error (%)",
                                 "skill_vs_best_baseline_%": "Better than best simple rule (%)", "note": "Note"})
    st.dataframe(pretty, hide_index=True, width="stretch")
    st.caption("Avg error = how far off the model was on average (₹ per quintal). 'Better than best simple rule' > 0 "
               "means the model beats the simple baselines. If no model beats the baseline, trust the baseline. "
               "The shaded band on the chart is an approximate 95% interval built from those test errors.")
    st.download_button("⬇️ Download forecast (CSV)", fc.round(1).to_csv(), f"forecast_{com}_{mk}.csv", "text/csv")


def weather_analysis(b: dict) -> None:
    df, rain = b["prices"], b["rain"]
    if df.empty:
        st.info("No data for the current filters.")
        return
    st.caption("Do prices and arrivals follow the seasons, and does heavy rain disturb the market?")
    sp = seasonal_profile(df)
    l, r = st.columns(2)
    l.plotly_chart(heatmap(sp.pivot(index="commodity", columns="month", values="modal_price_index").round(2) - 1,
                           "Seasonal price deviation from annual mean"), width="stretch")
    r.plotly_chart(heatmap(sp.pivot(index="commodity", columns="month", values="arrivals_tonnes_index").round(2) - 1,
                           "Seasonal arrivals deviation from annual mean"), width="stretch")
    st.caption("Colours show how far each month is above (+) or below (−) the commodity's annual average (0 = average).")
    if rain.empty:
        st.warning("No rainfall data loaded. Upload IMD district rainfall (date, district, rainfall_mm) to enable weather analysis.")
        return
    dists = sorted(set(rain["district"]) & set(df["district"]))
    rm = rain[rain["district"].isin(dists)].set_index("date").groupby("district")["rainfall_mm"].resample("MS").sum().reset_index()
    st.plotly_chart(style(palette(px.line(rm, x="date", y="rainfall_mm", color="district", title="Monthly rainfall (mm)"))),
                    width="stretch")
    c1, c2 = st.columns(2)
    com = c1.selectbox("Commodity", sorted(df["commodity"].unique()), key="wx_commodity")
    mk = c2.selectbox("Market", sorted(df[df["commodity"] == com]["market"].unique()), key="wx_market")
    dist = df[df["market"] == mk]["district"].iloc[0]
    ts = daily_series(df, com, mk)
    rs = rain[rain["district"] == dist].set_index("date")["rainfall_mm"].asfreq("D")
    st.plotly_chart(heatmap(correlation_table(ts, rs), f"Rank correlation (weekly) — {com}, {mk} / {dist} rainfall"),
                    width="stretch")
    st.caption("1 = move together, −1 = move in opposite directions, 0 = no relationship (+0.3 or beyond is worth a look). "
               "Correlation does not prove one causes the other.")
    wr = with_rain(df[df["commodity"] == com], rain)
    st.plotly_chart(style(px.scatter(wr, x="rainfall_mm", y="arrivals_tonnes", color="market", opacity=0.5,
                                     title="Weekly rainfall vs arrivals")), width="stretch")
    st.subheader("Weather-related disruptions")
    w = ts.resample("W").agg({"modal_price": "mean", "arrivals_tonnes": "sum"}).assign(rain=rs.resample("W").sum())
    heavy = w[w["rain"] > w["rain"].quantile(0.95)].copy()
    heavy["arrivals_vs_median_%"] = (heavy["arrivals_tonnes"] / w["arrivals_tonnes"].median() - 1) * 100
    heavy["next_week_price_%"] = (w["modal_price"].shift(-1) / w["modal_price"] - 1).reindex(heavy.index) * 100
    st.write("Weeks with the heaviest 5% rainfall and what followed:")
    st.dataframe(heavy.round(1).rename(columns={"rain": "Rain (mm)", "arrivals_tonnes": "Arrivals (t)",
                                                 "arrivals_vs_median_%": "Arrivals vs usual week (%)",
                                                 "next_week_price_%": "Next week's price change (%)"}),
                 width="stretch")


def market_comparison(b: dict) -> None:
    df = b["prices"]
    if df.empty:
        st.info("No data for the current filters.")
        return
    st.caption("Where is a commodity cheapest and costliest right now? Big gaps between nearby markets point to selling "
               "opportunities (if the gap exceeds transport and commission costs, which are not included).")
    com = st.selectbox("Commodity", sorted(df["commodity"].unique()), key="mc_commodity")
    sp = market_spread(df, com)
    if sp.empty:
        st.info("No recent quotes for this commodity.")
        return
    best, worst = sp.iloc[0], sp.iloc[-1]
    c = st.columns(3)
    c[0].metric("Highest price market", best["market"], f"₹{best['modal_price']:,.0f}/quintal")
    c[1].metric("Lowest price market", worst["market"], f"₹{worst['modal_price']:,.0f}/quintal")
    c[2].metric("Spread", f"{(best['modal_price'] / worst['modal_price'] - 1) * 100:.1f}%",
                help="How much higher the costliest market is than the cheapest one.")
    st.plotly_chart(style(px.bar(sp, x="market", y="modal_price", error_y=sp["max_price"] - sp["modal_price"],
                                 error_y_minus=sp["modal_price"] - sp["min_price"], color="vs_median_%",
                                 color_continuous_scale="RdYlGn", title="Latest modal price with min–max range")),
                    width="stretch")
    st.caption("Bar = latest modal price in each market; whiskers = that day's minimum–maximum range; colour = how far "
               "above (red) or below (green) the median market price.")
    st.write("**Latest observations** (each market's most recent report in the last 7 days of data):")
    st.dataframe(sp.rename(columns={"market": "Market", "district": "District", "date": "Date",
                                    "modal_price": "Price (₹/q)", "min_price": "Min (₹/q)", "max_price": "Max (₹/q)",
                                    "arrivals_tonnes": "Arrivals (t)", "vs_median_%": "Vs median (%)"}),
                 hide_index=True, width="stretch")
    st.caption("Price gaps exclude transport, commission (typically several %), loading and quality differences. "
               "A gap is an opportunity only if it exceeds these costs.")
    d = df[df["commodity"] == com].set_index("date").groupby("market")["modal_price"].resample("W").mean().reset_index()
    st.plotly_chart(style(palette(px.line(d, x="date", y="modal_price", color="market", title="Weekly price by market"))),
                    width="stretch")
    v = d.pivot(index="date", columns="market", values="modal_price").pct_change(fill_method=None).std() * 100
    st.plotly_chart(style(px.bar(v.sort_values().reset_index(), x="market", y=0,
                                 labels={"0": "Weekly price change std (%)"}, title="Volatility by market")),
                    width="stretch")
    st.caption("Higher bars = that market's prices swing more from week to week.")


def insights(b: dict) -> None:
    if b["comp"].empty or b["prices"].empty:
        st.info("No data for the current filters.")
        return
    latest = _latest(b)
    rank = commodity_ranking(latest)
    ins = generate(b["prices"], latest, rank)
    st.caption("Short, rule-based recommendations. An insight appears only when its evidence threshold is met — e.g. "
               "arrivals at least 30% above the seasonal average AND a price fall of 10% or more in 14 days; or a "
               "cheapest-to-costliest market gap of 15% or more.")
    types = sorted({i["type"] for i in ins})
    sel = st.multiselect("Insight types", types, default=types, key="ins_types")
    for i in [x for x in ins if x["type"] in sel]:
        box = st.error if i["level"] == "High" else st.warning if i["level"] == "Moderate" else st.info
        box(f"**{i['type']}** — {i['text']}\n\n➡️ *{i['action']}*")
    if not ins:
        st.success("No insight thresholds are triggered by the current data and filters.")
    lines = [f"# Market Intelligence Report", f"Source: {b['source']}",
             f"Period: {b['range'][0]:%d %b %Y} – {b['range'][1]:%d %b %Y}", "",
             "## Commodity risk ranking (potential surplus/wastage risk proxy — not measured waste)",
             rank[["commodity", "risk_score", "risk_category", "top_factor"]].to_string(index=False), "", "## Insights"]
    lines += [f"- **{i['type']}**: {i['text']} — {i['action']}" for i in ins]
    st.download_button("⬇️ Download report (Markdown)", "\n".join(lines), "market_intelligence_report.md")


# ------------------------------------------------------------------ Overview tabs: data / SQL / about
def data_quality(b: dict) -> None:
    df = b.get("all_prices", b["prices"])
    st.subheader("Cleaning report")
    st.caption("What the cleaning step did to the raw files: rows in, rows out, duplicates removed, etc.")
    st.dataframe(pd.Series(b["report"], name="value").rename_axis("check").reset_index(), hide_index=True)
    st.subheader("Arrivals coverage")
    st.caption("Arrival quantities come from the CEDA AGMARKNET mirror (daily district totals). The mirror ends on "
               "30 Oct 2025, so later dates carry prices only; this table shows how much of each year has arrivals.")
    has = df["arrivals_tonnes"].notna().rename("has_arr")
    cov = (pd.DataFrame({"year": df["date"].dt.year, "has_arr": has})
           .groupby("year").agg(price_rows=("has_arr", "size"), with_arrivals=("has_arr", "sum")).reset_index())
    cov["arrivals_%"] = (cov["with_arrivals"] / cov["price_rows"] * 100).round(1).astype(str) + "%"
    st.dataframe(cov.rename(columns={"year": "Year", "price_rows": "Price rows", "with_arrivals": "Rows with arrivals"}),
                 hide_index=True, width="stretch")
    st.subheader("Coverage by commodity & market")
    cov = df.groupby(["commodity", "market"]).agg(first=("date", "min"), last=("date", "max"), rows=("date", "size"),
                                                  flagged_outliers=("price_outlier_flag", "sum")).reset_index()
    st.dataframe(cov, hide_index=True, width="stretch")
    st.subheader("Summary statistics by commodity & market")
    ss = summary_stats(df, ("commodity", "market")).rename(columns={
        "commodity": "Commodity", "market": "Market", "mean": "Mean price (₹/q)", "median": "Median price (₹/q)",
        "std": "Std dev (₹/q)", "min": "Min (₹/q)", "max": "Max (₹/q)", "count": "Days",
        "cv_pct": "Variability (CV %)", "avg_arrivals_t": "Avg arrivals (t)"})
    st.dataframe(ss, hide_index=True, width="stretch")
    st.subheader("Data sources")
    st.markdown("""
| Source | Use | URL |
|---|---|---|
| AGMARKNET | Daily mandi prices & arrivals (source data) | https://agmarknet.gov.in |
| data.gov.in | Historical mandi prices, resource `35985678-…` (Open Govt. Data Licence) | https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity |
| data.gov.in | Live daily snapshot (prices only), resource `9ef84268-…` | https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi |
| CEDA AGMARKNET mirror | Daily district-level arrivals (tonnes), 2020 – Oct 2025 | https://agmarknet.ceda.ashoka.edu.in |
| Open-Meteo | District daily rainfall (ERA5, CC BY 4.0) | https://open-meteo.com |
""")


def sql_explorer(b: dict) -> None:
    st.caption("Every number here comes from SQL running against a SQLite star schema built from the cleaned data. "
               "The queries live in `sql/03_analysis.sql` and can be reused in any SQL tool.")
    prices, rain = b["all_prices"], b["rain"]
    if prices.empty:
        st.warning("No data loaded.")
        return

    @st.cache_resource(show_spinner="Building the SQLite warehouse…")
    def _warehouse(fingerprint: str, _prices, _rain):
        return sql_store.open_cached_database(state.CACHE_DIR / "warehouse.sqlite", fingerprint, _prices, _rain)

    # content-based key: matches the prebuilt warehouse shipped with the repo and rebuilds after data changes
    fingerprint = state.warehouse_key()
    conn = _warehouse(fingerprint, prices, rain)

    tab_q, tab_schema, tab_run = st.tabs(["📋 Business questions", "🧱 Schema", "⌨️ Run your own SQL"], key="sql_tabs")
    with tab_q:
        catalog = sql_store.query_catalog()
        name = st.selectbox("Question", list(catalog), key="sql_question")
        st.caption(catalog[name]["description"])
        st.code(catalog[name]["sql"], language="sql")
        try:
            ck = f"{fingerprint}|{name}"
            if ck not in _SQL_CACHE:
                _SQL_CACHE[ck] = sql_store.run(conn, catalog[name]["sql"])
                if len(_SQL_CACHE) > 40:
                    _SQL_CACHE.pop(next(iter(_SQL_CACHE)))
            res = _SQL_CACHE[ck]
            st.dataframe(res, width="stretch", hide_index=True)
            st.download_button("⬇️ Download result (CSV)", res.to_csv(index=False),
                               f"sql_{name.lower().replace(' ', '_')}.csv", "text/csv")
        except sqlite3.Error as e:
            st.error(f"SQL error: {e}")
    with tab_schema:
        st.dataframe(sql_store.schema_overview(conn), width="stretch", hide_index=True)
        with st.expander("Star schema (tables only)"):
            st.code("""dim_date ──┐            dim_market ──┐
           ├─ fact_price ──┘
dim_commodity ──┘
dim_date ── fact_rainfall (district)""", language="text")
    with tab_run:
        q = st.text_area("SQL", "SELECT * FROM v_price_momentum LIMIT 20;", height=140, key="sql_text")
        if st.button("▶️ Run query", key="sql_run"):
            try:
                st.dataframe(sql_store.run(conn, q), width="stretch", hide_index=True)
            except sqlite3.Error as e:
                st.error(f"SQL error: {e}")


def about(b: dict) -> None:
    st.subheader("An AI-assisted agricultural market analysis and early warning system")
    st.caption("Dayananda Sagar University · School of Engineering · Department of Computer Science & Technology  \n"
               "Presented by **Sneha K (ENG23CT0020)** · Guide: **Prof. Sayed Faizan**, Assistant Professor")
    st.markdown("""
**Main focus:** identifying potential surplus and wastage risks before they become serious market problems.
The system estimates *potential* surplus / wastage **risk** from market indicators; it does not measure actual food waste.

### Objectives
1. **Agricultural Market Analysis:** analyse commodity prices, market arrivals and seasonal trends → *the Commodity Intelligence, Market Comparison and Weather tabs of each commodity section*
2. **Potential Surplus Risk Identification:** identify unusual arrivals and falling prices → *the Surplus & Wastage Risk tab*
3. **Predictive Market Intelligence:** forecast prices and give data-driven insights → *Price Forecasting and Insights tabs*

### How the pieces fit together
| Step | Where it lives |
|---|---|
| 1 | Collect price & arrival data from AGMARKNET, data.gov.in and the CEDA mirror | `src/data_collection.py`, `scripts/fetch_datagov_history.py`, `scripts/fetch_ceda_arrivals.py` |
| 2 | Collect rainfall & seasonal information | `scripts/fetch_rainfall.py` (IMD file import or Open-Meteo ERA5) |
| 3 | Cleaning, preprocessing, EDA | `src/preprocessing.py`, `src/eda.py`, *Data & Quality* tab |
| 4 | Mean, std dev, % change, arrival anomalies | `src/statistical_analysis.py` |
| 5 | Isolation Forest / statistical anomaly detection | `detect_anomalies()` (vs z-score baseline) |
| 6 | Forecasting models vs baselines (MAE, RMSE) | `src/forecasting.py` |
| 7 | Potential surplus-risk score (arrival, price, seasonal indicators) | `src/risk_scoring.py` |
| 8 | Interactive Streamlit dashboard | `app.py`, `pages/`, `src/sections.py` |
""")
    st.markdown("### System architecture")
    st.graphviz_chart("""digraph{rankdir=TB; node[shape=box style="rounded,filled" fontname=Helvetica width=5];
a[label="DATA SOURCES\\nAGMARKNET | data.gov.in | CEDA | Open-Meteo" fillcolor="#e3f1d8"];
b[label="DATA COLLECTION AND PREPROCESSING\\nData Cleaning | Integration | Transformation" fillcolor="#dbe9fb"];
c[label="DATA ANALYSIS\\nPrice Trends | Market Arrivals | Seasonal Analysis" fillcolor="#fcefd9"];
d[label="PREDICTIVE ANALYTICS\\nAnomaly Detection | Price Forecasting | Risk Scoring" fillcolor="#ece4f7"];
e[label="INTERACTIVE DASHBOARD\\nStreamlit | Plotly" fillcolor="#d9f1f4"];
f[label="OUTPUT\\nMarket Insights | Price Forecasts | Surplus-Risk Alerts" fillcolor="#e3f1d8"];
a->b->c->d->e->f}""")
    st.markdown("""
### Data science & ML pipeline
| Component | Implementation |
|---|---|
| Dataset | AGMARKNET mandi prices, daily district arrivals, rainfall — Karnataka, 2020 onwards |
| Preprocessing | Missing values, duplicate removal, name/district standardisation, outlier flagging |
| Data analysis | Price trends, market comparisons, seasonal patterns, rainfall correlations |
| ML techniques | Isolation Forest (unusual days); Holt-Winters ETS & Gradient Boosting (forecasts) |
| Risk identification | High arrivals + declining prices (+ volatility, seasonality, rainfall) → risk score & alerts |
| Evaluation | MAE, RMSE (and MAPE) vs naive & seasonal-naive baselines on a chronological hold-out |

### Literature survey
| Paper | Relevance | Gap addressed here |
|---|---|---|
| Yeasin et al. (2024), *Understanding Price Volatility and Seasonality in Agricultural Commodities in India* | Volatility, seasonality, arrivals & rainfall analysis | No integrated early-warning dashboard |
| Manogna et al. (2025), *Enhancing Agricultural Commodity Price Forecasting with Deep Learning* | Statistical vs ML vs DL forecasting comparison | Forecasting only; no surplus-risk or recommendations |
| Mahajan et al. (2026), *Forecasting Agricultural Commodity Prices Using Machine Learning Models* | AGMARKNET mandi data for regional forecasting | No arrival anomalies, rainfall or wastage-risk indicators |

**Research gap:** this system combines price analysis, arrival anomaly detection, seasonal & weather analysis, price
forecasting and a transparent potential surplus-risk indicator in one interactive platform.
""")
