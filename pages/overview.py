import plotly.express as px
import streamlit as st
from src import state
from src.eda import monthly_trend
from src.risk_scoring import latest_risk, commodity_ranking
from src.insights import generate
from src.visualisations import style, risk_bar, palette

b = state.get()
st.title("📊 Overview")
state.banner()
df, comp = b["prices"], b["comp"]
if df.empty:
    st.info("No data for the current filters.")
    st.stop()
latest = latest_risk(comp) if not comp.empty else None
rank = commodity_ranking(latest) if latest is not None and not latest.empty else None
c = st.columns(5, gap="small")
c[0].metric("Commodities", df["commodity"].nunique())
c[1].metric("Markets", df["market"].nunique())
last30 = df[df["date"] > df["date"].max() - __import__("pandas").Timedelta(days=30)]
c[2].metric("Avg price (30d)", f"₹{last30['modal_price'].mean():,.0f}/q")
c[3].metric("High-risk pairs", int((latest["risk_category"] == "High").sum()) if latest is not None else 0,
            help="Commodity x market pairs whose latest surplus-risk proxy score >= 0.60")
c[4].metric("Latest data", f"{df['date'].max():%d %b %y}")

l, r = st.columns([3, 2])
with l:
    n_opt = st.selectbox("Commodities in the price chart", ["Top 8", "Top 15", "All"], index=0,
                         help="With many commodities a single chart gets unreadable; the default shows the "
                              "8 commodities with the most price records under the current filters.")
    n_top = None if n_opt == "All" else int(n_opt.split()[1])
    keep = df["commodity"].value_counts().head(n_top).index if n_top else df["commodity"].unique()
    mt = monthly_trend(df[df["commodity"].isin(keep)])
    l.plotly_chart(style(palette(px.line(mt, x="date", y="modal_price", color="commodity",
                                         title="Monthly average modal price (₹/quintal)"))),
                   use_container_width=True)
if rank is not None:
    shown = rank.head(12)
    r.plotly_chart(risk_bar(shown, "commodity",
                            title=f"Top {len(shown)} by surplus-risk proxy (latest)"),
                   use_container_width=True)
st.subheader("Key market insights")
ins = generate(df, latest, rank) if latest is not None else []
for i in ins[:5]:
    (st.error if i["level"] == "High" else st.warning if i["level"] == "Moderate" else st.info)(f"**{i['type']}** — {i['text']}")
if not ins:
    st.write("No insight thresholds are met by the current data.")
st.download_button("⬇️ Download filtered dataset (CSV)", df.to_csv(index=False), "filtered_market_data.csv", "text/csv")
