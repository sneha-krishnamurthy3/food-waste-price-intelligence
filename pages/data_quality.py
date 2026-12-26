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
| AGMARKNET | Daily mandi prices & arrivals (source data) | https://agmarknet.gov.in |
| data.gov.in | Historical mandi prices, resource `35985678-…` (Open Govt. Data Licence) | https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity |
| data.gov.in | Live daily snapshot (prices only), resource `9ef84268-…` | https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi |
| CEDA AGMARKNET mirror | Daily district-level arrivals (tonnes), 2020 – Oct 2025 | https://agmarknet.ceda.ashoka.edu.in |
| Open-Meteo | District daily rainfall (ERA5, CC BY 4.0) | https://open-meteo.com |
""")
