import pandas as pd
import plotly.express as px
import streamlit as st
from src import state
from src.preprocessing import daily_series
from src.statistical_analysis import add_rolling, change_metrics, detect_anomalies, summary_stats, STAT_HELP
from src.statistical_analysis import seasonal_profile
from src.eda import price_vs_arrivals
from src.visualisations import price_with_ma, style, palette

b = state.get()
st.title("🥕 Commodity Intelligence")
state.banner()
df = b["prices"]
if df.empty:
    st.stop()
com = st.selectbox("Commodity", sorted(df["commodity"].unique()))
mk = st.selectbox("Market", ["All markets (arrival-weighted)"] + sorted(df[df["commodity"] == com]["market"].unique()))
ts = daily_series(df, com, None if mk.startswith("All") else mk)
t = add_rolling(ts)
ch = change_metrics(ts["modal_price"])
s = summary_stats(df[df["commodity"] == com]).iloc[0]
c = st.columns(6)
c[0].metric("Mean", f"₹{s['mean']:,.0f}", help=STAT_HELP["Mean"])
c[1].metric("Median", f"₹{s['median']:,.0f}", help=STAT_HELP["Median"])
c[2].metric("Std dev", f"₹{s['std']:,.0f}", help=STAT_HELP["Std dev"])
c[3].metric("CV", f"{s['cv_pct']:.1f}%", help=STAT_HELP["CV %"])
for i, k in enumerate(["weekly_%", "monthly_%"]):
    if k in ch:
        c[4 + i].metric(k.replace("_%", " change"), f"{ch[k]:+.1f}%")
win = st.radio("Chart window", ["6M", "1Y", "2Y", "All"], index=1, horizontal=True,
               help="The full history spans several years; a shorter window keeps the daily price, 7-day and 30-day averages readable.")
tw = t if win == "All" else t[t.index >= t.index.max() - pd.Timedelta(days={"6M": 183, "1Y": 365, "2Y": 730}[win])]
st.plotly_chart(price_with_ma(tw, f"{com} — {mk}"), use_container_width=True)
l, r = st.columns(2)
l.plotly_chart(style(px.bar(ts.resample("W").sum().reset_index(), x="date", y="arrivals_tonnes",
                            title="Weekly arrivals (tonnes)")), use_container_width=True)
pva = price_vs_arrivals(df, com)
r.plotly_chart(style(px.scatter(pva, x="arrivals_tonnes", y="modal_price", color="market", trendline=None,
                                title="Arrivals vs price (weekly means)", opacity=0.6)), use_container_width=True)
d = df[df["commodity"] == com]
l, r = st.columns(2)
box = px.box(d, x="market", y="modal_price", title="Price distribution by market")
box.update_xaxes(tickangle=-45)
l.plotly_chart(style(box, h=460), use_container_width=True, config={"scrollZoom": True})
l.caption("Drag a box to zoom into a few markets, scroll to zoom, double-click to reset — or narrow the Markets filter in the sidebar.")
sp = seasonal_profile(d)
r.plotly_chart(style(palette(px.line(sp, x="month", y=["modal_price_index", "arrivals_tonnes_index"], markers=True,
                                    title="Seasonal index (1.0 = annual average)"))), use_container_width=True)
st.subheader("Unusual changes (anomaly detection)")
st.caption("Isolation Forest on [seasonal arrival z-score, 7-day price change, 30-day volatility] compared with a simple "
           "|z|>3 rule baseline. Flags are candidates for review, not confirmed events.")
an = detect_anomalies(ts)
fig = palette(px.line(an.reset_index(), x="date", y="modal_price", title="Detected anomalies"))
pts = an[an["iforest_anomaly"]].reset_index()
fig.add_scatter(x=pts["date"], y=pts["modal_price"], mode="markers", name="Isolation Forest", marker=dict(color="#c62828", size=8))
zp = an[an["zscore_anomaly"]].reset_index()
fig.add_scatter(x=zp["date"], y=zp["modal_price"], mode="markers", name="z-score baseline", marker=dict(symbol="x", color="#1565c0"))
st.plotly_chart(style(fig), use_container_width=True)
both = (an["iforest_anomaly"] & an["zscore_anomaly"]).sum()
st.write(f"Isolation Forest: **{an['iforest_anomaly'].sum()}** days · z-score rule: **{an['zscore_anomaly'].sum()}** days · "
         f"agree on **{both}**. Isolation Forest also catches combinations (e.g. moderate glut + moderate price fall) "
         "that no single z-score exceeds.")
st.dataframe(an[an["iforest_anomaly"]][["modal_price", "arrivals_tonnes", "arr_z", "chg7", "vol30"]].round(2).tail(15),
             use_container_width=True)
