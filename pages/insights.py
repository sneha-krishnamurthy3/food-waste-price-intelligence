import pandas as pd
import streamlit as st
from src import state
from src.insights import generate
from src.risk_scoring import latest_risk, commodity_ranking

b = state.get()
st.title("💡 Insights & Recommendations")
state.banner()
if b["comp"].empty:
    st.stop()
latest = latest_risk(b["comp"])
rank = commodity_ranking(latest)
ins = generate(b["prices"], latest, rank)
types = sorted({i["type"] for i in ins})
sel = st.multiselect("Insight types", types, default=types)
for i in [x for x in ins if x["type"] in sel]:
    box = st.error if i["level"] == "High" else st.warning if i["level"] == "Moderate" else st.info
    box(f"**{i['type']}** — {i['text']}\n\n➡️ *{i['action']}*")
if not ins:
    st.success("No insight thresholds are triggered by the current data and filters.")
st.caption("Insights are generated only when a documented threshold is met (e.g. arrivals ≥1.3× seasonal average AND "
           "14-day price fall ≥10%; market gap ≥15%; volatility ≥1.5× peer median; seasonal index ≤0.85).")
lines = [f"# Market Intelligence Report", f"Source: {b['source']}", f"Period: {b['range'][0]:%d %b %Y} – {b['range'][1]:%d %b %Y}",
         "", "## Commodity risk ranking (potential surplus/wastage risk proxy — not measured waste)",
         rank[["commodity", "risk_score", "risk_category", "top_factor"]].to_string(index=False), "", "## Insights"]
lines += [f"- **{i['type']}**: {i['text']} — {i['action']}" for i in ins]
st.download_button("⬇️ Download report (Markdown)", "\n".join(lines), "market_intelligence_report.md")
