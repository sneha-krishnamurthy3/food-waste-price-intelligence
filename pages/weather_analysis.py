import plotly.express as px
import streamlit as st
from src import state
from src.eda import with_rain
from src.preprocessing import daily_series
from src.statistical_analysis import seasonal_profile, correlation_table
from src.visualisations import style, heatmap, palette

b = state.get()
st.title("🌧️ Weather & Seasonal Analytics")
state.banner()
df, rain = b["prices"], b["rain"]
sp = seasonal_profile(df)
l, r = st.columns(2)
l.plotly_chart(heatmap(sp.pivot(index="commodity", columns="month", values="modal_price_index").round(2) - 1,
                       "Seasonal price deviation from annual mean"), use_container_width=True)
r.plotly_chart(heatmap(sp.pivot(index="commodity", columns="month", values="arrivals_tonnes_index").round(2) - 1,
                       "Seasonal arrivals deviation from annual mean"), use_container_width=True)
if rain.empty:
    st.warning("No rainfall data loaded. Upload IMD district rainfall (date, district, rainfall_mm) to enable weather analysis.")
    st.stop()
dists = sorted(set(rain["district"]) & set(df["district"]))
rm = rain[rain["district"].isin(dists)].set_index("date").groupby("district")["rainfall_mm"].resample("MS").sum().reset_index()
st.plotly_chart(style(palette(px.line(rm, x="date", y="rainfall_mm", color="district", title="Monthly rainfall (mm)"))),
                use_container_width=True)
c1, c2 = st.columns(2)
com = c1.selectbox("Commodity", sorted(df["commodity"].unique()))
mk = c2.selectbox("Market", sorted(df[df["commodity"] == com]["market"].unique()))
dist = df[df["market"] == mk]["district"].iloc[0]
ts = daily_series(df, com, mk)
rs = rain[rain["district"] == dist].set_index("date")["rainfall_mm"].asfreq("D")
st.plotly_chart(heatmap(correlation_table(ts, rs), f"Spearman correlations (weekly) — {com}, {mk} / {dist} rainfall"),
                use_container_width=True)
st.caption("Spearman correlation is used because relationships are monotonic but not necessarily linear. Correlation "
           "does not imply causation; ±0.3 or more is worth investigating.")
wr = with_rain(df[df["commodity"] == com], rain)
st.plotly_chart(style(px.scatter(wr, x="rainfall_mm", y="arrivals_tonnes", color="market", opacity=0.5,
                                 title="Weekly rainfall vs arrivals")), use_container_width=True)
st.subheader("Weather-related disruptions")
w = ts.resample("W").agg({"modal_price": "mean", "arrivals_tonnes": "sum"}).assign(rain=rs.resample("W").sum())
heavy = w[w["rain"] > w["rain"].quantile(0.95)].copy()
heavy["arrivals_vs_median_%"] = (heavy["arrivals_tonnes"] / w["arrivals_tonnes"].median() - 1) * 100
heavy["next_week_price_%"] = (w["modal_price"].shift(-1) / w["modal_price"] - 1).reindex(heavy.index) * 100
st.write("Weeks with the heaviest 5% rainfall and what followed:")
st.dataframe(heavy.round(1), use_container_width=True)
