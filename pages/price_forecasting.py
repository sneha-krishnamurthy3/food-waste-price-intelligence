import streamlit as st
from src import state
from src.config import MIN_FORECAST_OBS
from src.forecasting import evaluate, forecast, MODELS
from src.preprocessing import daily_series
from src.visualisations import forecast_chart

b = state.get()
st.title("📈 Price Forecasting")
state.banner()
df = b["prices"]
c1, c2, c3 = st.columns(3)
com = c1.selectbox("Commodity", sorted(df["commodity"].unique()))
mk = c2.selectbox("Market", sorted(df[df["commodity"] == com]["market"].unique()))
hz = c3.radio("Horizon", [7, 30], horizontal=True, format_func=lambda x: f"{x} days")
s = daily_series(df, com, mk)["modal_price"]
n = s.notna().sum()
if n < MIN_FORECAST_OBS:
    st.warning(f"Only {n} observations — at least {MIN_FORECAST_OBS} are needed for a reliable forecast.")
    st.stop()


@st.cache_data(show_spinner="Training & evaluating models…")
def run(series, horizon):
    met, preds = evaluate(series, test_days=30)
    best = met.dropna(subset=["MAE"]).sort_values("MAE").iloc[0]["model"]
    err = preds["actual"] - preds[best]
    return met, preds, best, forecast(series, best, horizon, err)


met, preds, best, fc = run(s, hz)
choice = st.selectbox("Model for future forecast", list(MODELS), index=list(MODELS).index(best),
                      help="Default = lowest hold-out MAE.")
if choice != best:
    fc = forecast(s, choice, hz, preds["actual"] - preds[choice])
hist = s.ffill().iloc[-180:]
st.plotly_chart(forecast_chart(hist, fc, preds, f"{com} · {mk} — {hz}-day forecast ({choice})"), use_container_width=True)
c = st.columns(3)
c[0].metric("Last price", f"₹{hist.iloc[-1]:,.0f}")
c[1].metric(f"Forecast day {hz}", f"₹{fc['forecast'].iloc[-1]:,.0f}", f"{(fc['forecast'].iloc[-1] / hist.iloc[-1] - 1) * 100:+.1f}%")
c[2].metric("95% interval (end)", f"₹{fc['lower'].iloc[-1]:,.0f} – {fc['upper'].iloc[-1]:,.0f}")
st.subheader("Model evaluation (chronological hold-out: last 30 days)")
st.dataframe(met, hide_index=True, use_container_width=True)
st.caption("Trained only on data before the hold-out window (no leakage). Skill > 0 means the model beats the best "
           "naive baseline. If no model beats the baseline, trust the baseline. Intervals are approximate, derived "
           "from hold-out errors.")
st.download_button("⬇️ Download forecast (CSV)", fc.round(1).to_csv(), f"forecast_{com}_{mk}.csv", "text/csv")
