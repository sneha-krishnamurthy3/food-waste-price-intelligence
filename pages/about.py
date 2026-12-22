import streamlit as st

st.title("Food Waste and Price Intelligence")
st.subheader("An AI-Assisted Agricultural Market Analysis and Early Warning System")
st.caption("Dayananda Sagar University · School of Engineering · Department of Computer Science & Technology  \n"
           "Presented by **Sneha K (ENG23CT0020)** · Guide: **Prof. Sayed Faizan**, Assistant Professor")
st.markdown("""
**Main focus:** identifying potential surplus and wastage risks before they become serious market problems.
The system estimates *potential* surplus / wastage **risk** from market indicators; it does not measure actual food waste.

### Objectives
1. **Agricultural Market Analysis:** analyse commodity prices, market arrivals and seasonal trends → *Overview, Commodity Intelligence, Market Comparison, Weather & Seasonality*
2. **Potential Surplus Risk Identification:** identify unusual arrivals and falling prices → *Surplus & Wastage Risk* (Isolation Forest + transparent risk score)
3. **Predictive Market Intelligence:** forecast prices and give data-driven insights → *Price Forecasting, Insights & Recommendations*

### Proposed methodology → where it is implemented
| # | Step | Module |
|---|---|---|
| 1 | Collect price & arrival data from AGMARKNET and data.gov.in | `src/data_collection.py`, `scripts/fetch_datagov_history.py` |
| 2 | Collect rainfall & seasonal information | `scripts/fetch_rainfall.py` (IMD file import or Open-Meteo ERA5) |
| 3 | Cleaning, preprocessing, EDA | `src/preprocessing.py`, `src/eda.py`, *Data & Quality* page |
| 4 | Mean, std dev, % change, arrival anomalies | `src/statistical_analysis.py` |
| 5 | Isolation Forest / statistical anomaly detection | `detect_anomalies()` (vs z-score baseline) |
| 6 | Forecasting models vs baselines (MAE, RMSE) | `src/forecasting.py` |
| 7 | Potential surplus-risk score (arrival, price, seasonal indicators) | `src/risk_scoring.py` |
| 8 | Interactive Streamlit dashboard | `app.py`, `pages/` |
""")
st.markdown("### System architecture")
st.graphviz_chart("""digraph{rankdir=TB; node[shape=box style="rounded,filled" fontname=Helvetica width=5];
a[label="DATA SOURCES\\nAGMARKNET | data.gov.in | IMD" fillcolor="#e3f1d8"];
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
| Dataset | AGMARKNET prices and market arrivals, initially Karnataka |
| Preprocessing | Missing values, duplicate removal, name/district standardisation, outlier flagging |
| Data analysis | Price trends, market comparisons, seasonal patterns, rainfall correlations |
| ML techniques | Isolation Forest (anomalies); Holt-Winters ETS & Gradient Boosting (forecasting) |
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
