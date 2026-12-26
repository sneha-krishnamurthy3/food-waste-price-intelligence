import plotly.express as px
import streamlit as st
from src import state
from src.config import RISK_COLOURS
from src.risk_scoring import latest_risk, commodity_ranking, validate, COMPONENTS, LABELS, __doc__ as METHOD
from src.visualisations import risk_bar, style, palette

b = state.get()
st.title("⚠️ Potential Surplus & Wastage Risk")
state.banner()
st.info("This score is an **analytical proxy** for potential market surplus / wastage risk built from arrivals, prices, "
        "seasonality and rainfall. It is **not** a measurement of actual food waste.")
comp = b["comp"]
if comp.empty:
    st.warning("Not enough data to compute risk.")
    st.stop()
if b["prices"]["arrivals_tonnes"].notna().mean() < 0.5:
    st.warning("Arrival quantities are missing for most rows in this selection, so the arrival-anomaly component is "
               "skipped and weights are re-normalised. Daily arrivals are merged from the CEDA AGMARKNET mirror "
               "(district totals, available up to 30 Oct 2025 and for the districts it covers); later dates and the "
               "data.gov.in live snapshot carry prices only. The arrival component is enabled wherever arrivals exist.")
latest = latest_risk(comp)
rank = commodity_ranking(latest)
st.subheader("Commodity ranking")
st.plotly_chart(risk_bar(rank, "commodity"), use_container_width=True)
st.dataframe(rank, use_container_width=True, hide_index=True,
             column_config={"risk_score": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=1, format="%.2f")})
st.subheader("Contributing factors")
long = rank.melt("commodity", COMPONENTS, "factor", "value")
long["factor"] = long["factor"].map(LABELS)
st.plotly_chart(style(px.bar(long, x="commodity", y="value", color="factor", barmode="group",
                             title="Component scores (0-1, market mean)")), use_container_width=True)
st.subheader("Market-level indicators & explanations")
cat = st.multiselect("Show categories", list(RISK_COLOURS), default=list(RISK_COLOURS))
show = latest[latest["risk_category"].isin(cat)][["commodity", "market", "date", "risk_score", "risk_category",
                                                  "arrival_ratio", "price_change_14d_%", "explanation"]]
num = show.select_dtypes("number").columns
show = show.assign(**{c: show[c].round(2) for c in num})
st.dataframe(show, use_container_width=True, hide_index=True)
alerts = latest[(latest["arrival_ratio"] >= 1.3) & (latest["price_change_14d_%"] <= -10)]
st.subheader(f"High-arrival + falling-price alerts ({len(alerts)})")
for _, r in alerts.iterrows():
    st.error(f"**{r['commodity']} · {r['market']}** — arrivals {r['arrival_ratio']:.1f}× normal, "
             f"price {r['price_change_14d_%']:+.1f}% (14d), as of {r['date']:%d %b %Y}")
st.subheader("Historical risk trend")
c = st.selectbox("Commodity", sorted(comp["commodity"].unique()))
h = comp[comp["commodity"] == c].set_index("date").groupby("market")["risk_score"].resample("W").mean().reset_index()
fig = palette(px.line(h, x="date", y="risk_score", color="market", title=f"Weekly mean risk score — {c}"))
fig.add_hline(y=0.6, line_dash="dot", line_color=RISK_COLOURS["High"])
fig.add_hline(y=0.33, line_dash="dot", line_color=RISK_COLOURS["Moderate"])
st.plotly_chart(style(fig), use_container_width=True)
st.subheader("Validation of the scoring logic")
st.caption("If the proxy is meaningful, High-risk days should be followed by prices *below* their 90-day norm and "
           "arrivals still above the seasonal normal over the next 14 days, i.e. a persisting surplus. Over 30 days "
           "prices usually rebound (mean reversion), which is why the score flags a short-term window. "
           "This is a consistency check on historical data, not proof of food waste.")
st.dataframe(validate(comp), hide_index=True, use_container_width=True)
with st.expander("📐 Methodology & formula"):
    st.code(METHOD.strip(), language="text")
    st.write("Current weights:", {LABELS[k]: round(v, 2) for k, v in b["weights"].items()})
st.download_button("⬇️ Download risk table (CSV)", latest.to_csv(index=False), "risk_latest.csv", "text/csv")
