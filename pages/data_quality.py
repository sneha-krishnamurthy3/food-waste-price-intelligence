import pandas as pd
import streamlit as st
from src import state
from src.statistical_analysis import summary_stats

b = state.get()
st.title("🧪 Data & Quality")
state.banner()
st.subheader("Cleaning report")
st.dataframe(pd.Series(b["report"], name="value").rename_axis("check").reset_index(), hide_index=True)
st.subheader("Coverage")
df = b["prices"]
cov = df.groupby(["commodity", "market"]).agg(first=("date", "min"), last=("date", "max"), rows=("date", "size"),
                                              flagged_outliers=("price_outlier_flag", "sum")).reset_index()
st.dataframe(cov, hide_index=True, use_container_width=True)
st.subheader("Summary statistics by commodity & market")
st.dataframe(summary_stats(df, ("commodity", "market")), hide_index=True, use_container_width=True)
st.subheader("Data sources")
st.markdown("""
| Source | Use | URL |
|---|---|---|
| AGMARKNET | Daily mandi prices & arrivals (manual CSV export) | https://agmarknet.gov.in |
| data.gov.in | Current daily mandi price API (Open Govt. Data Licence) | https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi |
| IMD | District rainfall | https://mausam.imd.gov.in / https://www.imdpune.gov.in |
| e-NAM | Trade data (where accessible) | https://enam.gov.in |
""")
