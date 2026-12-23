import plotly.express as px
import streamlit as st
from src import state
from src.insights import market_spread
from src.visualisations import style, palette

b = state.get()
st.title("🏪 Market Comparison")
state.banner()
df = b["prices"]
com = st.selectbox("Commodity", sorted(df["commodity"].unique()))
sp = market_spread(df, com)
if sp.empty:
    st.stop()
best, worst = sp.iloc[0], sp.iloc[-1]
c = st.columns(3)
c[0].metric("Highest price market", best["market"], f"₹{best['modal_price']:,.0f}/q")
c[1].metric("Lowest price market", worst["market"], f"₹{worst['modal_price']:,.0f}/q")
c[2].metric("Spread", f"{(best['modal_price'] / worst['modal_price'] - 1) * 100:.1f}%")
st.plotly_chart(style(px.bar(sp, x="market", y="modal_price", error_y=sp["max_price"] - sp["modal_price"],
                             error_y_minus=sp["modal_price"] - sp["min_price"], color="vs_median_%",
                             color_continuous_scale="RdYlGn", title="Latest modal price with min–max range")),
                use_container_width=True)
st.write("**Latest observations** (each market's most recent report in the last 7 days of data):")
st.dataframe(sp, hide_index=True, use_container_width=True)
st.caption("Price gaps exclude transport, commission (typically several %), loading and quality differences. "
           "A gap is an opportunity only if it exceeds these costs.")
d = df[df["commodity"] == com].set_index("date").groupby("market")["modal_price"].resample("W").mean().reset_index()
st.plotly_chart(style(palette(px.line(d, x="date", y="modal_price", color="market", title="Weekly price by market"))),
                use_container_width=True)
v = d.pivot(index="date", columns="market", values="modal_price").pct_change(fill_method=None).std() * 100
st.plotly_chart(style(px.bar(v.sort_values().reset_index(), x="market", y=0,
                             labels={"0": "Weekly price change std (%)"}, title="Volatility by market")),
                use_container_width=True)
