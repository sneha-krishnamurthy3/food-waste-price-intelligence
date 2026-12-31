"""Food Waste and Price Intelligence: An AI-Assisted Agricultural Market Analysis and Early Warning System.  Run:  streamlit run app.py"""
from pathlib import Path

import pandas as pd
import streamlit as st
from src import data_collection as dc
from src import produce, state
from src.config import DEFAULT_WEIGHTS
from src.risk_scoring import LABELS, score_values

st.set_page_config(page_title="Food Waste and Price Intelligence", page_icon="🌾", layout="wide")
st.markdown("""<style>
[data-testid="stMetricValue"]{font-size:1.3rem;overflow-wrap:break-word}
[data-testid="stMetricLabel"]{overflow-wrap:break-word}
[data-testid="stMetricValue"] .stMarkdownEllipsis,[data-testid="stMetricLabel"] .stMarkdownEllipsis,
[data-testid="stMetricValue"] p,[data-testid="stMetricLabel"] p{
  white-space:normal !important;overflow:visible !important;text-overflow:clip !important}
.block-container{padding-top:1.6rem}
/* the hover toolbar carries the per-chart zoom controls; keep it subtle */
.modebar{opacity:.6}
.modebar:hover{opacity:1}
/* make the sidebar resize handle and scrollbar visible so it is obvious you can drag/scroll */
[data-testid="stSidebarResizeHandle"]{background:#2e7d32 !important;opacity:.35;transition:opacity .15s !important}
[data-testid="stSidebarResizeHandle"]:hover,[data-testid="stSidebarResizeHandle"]:active{opacity:1 !important}
[data-testid="stSidebarContent"]{scrollbar-width:thin;scrollbar-color:#2e7d32 #e8f5e9}
[data-testid="stSidebarContent"]::-webkit-scrollbar{width:10px}
[data-testid="stSidebarContent"]::-webkit-scrollbar-track{background:#e8f5e9}
[data-testid="stSidebarContent"]::-webkit-scrollbar-thumb{background:#2e7d32;border-radius:8px}
div[data-testid="stSidebarNav"] li a span{font-size:0.95rem}
/* responsive: never squeeze side-by-side blocks - wrap instead */
@media (max-width: 1100px){
  [data-testid="stHorizontalBlock"]{flex-wrap:wrap}
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
  [data-testid="stHorizontalBlock"] > [data-testid="column"]{min-width:100% !important;flex:1 1 100% !important}
  /* metric rows (5 KPIs) wrap compactly instead of one per line */
  [data-testid="stHorizontalBlock"]:has([data-testid="stMetricLabel"]) > [data-testid="stColumn"]{min-width:160px !important;flex:1 1 160px !important}
}
@media (max-width: 900px){
  h1{font-size:1.9rem !important}
  h2{font-size:1.4rem !important}
  h3{font-size:1.15rem !important}
}
@media (max-width: 640px){
  .block-container{padding-left:0.9rem;padding-right:0.9rem}
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
  [data-testid="stHorizontalBlock"] > [data-testid="column"]{min-width:100% !important;flex:1 1 100% !important}
  [data-testid="stMetricValue"]{font-size:1.25rem}
  h1{font-size:1.5rem !important}
}
</style>""", unsafe_allow_html=True)

pg = st.navigation([
    st.Page("pages/overview.py", title="Overview", icon="📊", default=True),
    st.Page("pages/vegetables.py", title="Vegetables", icon="🥬"),
    st.Page("pages/fruits.py", title="Fruits", icon="🍎"),
    st.Page("pages/cereals_others.py", title="Cereals & Others", icon="🌾"),
], position="top")
section = pg.title if pg.title in produce.SECTIONS else None   # None on Overview → all commodities

with st.sidebar:
    st.title("🌾 Food Waste & Price Intelligence")
    st.caption("AI-assisted agricultural market analysis & early warning · Karnataka")
    with st.expander("🔄 Live data from data.gov.in"):
        st.caption("AGMARKNET publishes once a day, so this fetches the **latest available** mandi prices "
                   "for Karnataka - not tick-by-tick quotes. Snapshots are saved to data/raw and merged "
                   "with the history. Get a free API key at data.gov.in → My Account → API key.")
        live_key = st.text_input("API key", type="password",
                                 placeholder="optional if DATA_GOV_IN_API_KEY is set")
        if st.button("⬇️ Fetch latest snapshot"):
            try:
                with st.spinner("Contacting data.gov.in…"):
                    live = dc.fetch_datagov_prices(api_key=live_key or None)
                if live.empty:
                    st.warning("No records returned. Check the API key (data.gov.in → My Account → API key).")
                else:
                    saved = dc.save_snapshot(live)
                    st.success(f"Saved {len(live):,} rows to {Path(saved).name}. Reloading…")
                    st.rerun()
            except Exception as e:
                st.error(f"Live fetch failed: {e}")
    try:
        if dc.has_raw_prices():
            data = state.load_data()
            prices, rain, report, source = data["prices"], data["rain"], data["report"], data["source"]
            synthetic, comp_all = False, data["comp"]
        else:
            rp, rr = dc.load_sample()
            prices, rain, report = state.prepare(rp, rr)
            synthetic, source, comp_all = True, "SYNTHETIC SAMPLE (not government data)", None
    except Exception as e:
        st.error(f"Could not load data: {e}")
        st.stop()

    if prices.empty:
        st.error("No valid rows after cleaning.")
        st.stop()

    st.subheader("Filters")
    if section:
        # Only the commodities (and the markets trading them) of the current section are offered.
        st.caption(f"Showing **{section}** only — switch section in the top bar to see other commodities.")
        sec_mask = prices["commodity"].map({c: produce.section_of(c) for c in prices["commodity"].unique()}) == section
        coms = sorted(prices.loc[sec_mask, "commodity"].unique())
        mkts = sorted(prices.loc[sec_mask, "market"].unique())
    else:
        coms = sorted(prices["commodity"].unique())
        mkts = sorted(prices["market"].unique())
    if not coms:
        st.info(f"No {section.lower() if section else 'matching'} commodities are loaded yet.")
    sel_c = st.multiselect("Commodities", coms, default=coms)
    sel_m = st.multiselect("Markets", mkts, default=mkts)
    dmin, dmax = prices["date"].min().date(), prices["date"].max().date()
    dr = st.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
    d0, d1 = (pd.Timestamp(dr[0]), pd.Timestamp(dr[1])) if len(dr) == 2 else (pd.Timestamp(dmin), pd.Timestamp(dmax))

    with st.expander("⚖️ Risk-score weights"):
        w = {k: st.slider(LABELS[k], 0.0, 1.0, v, 0.05) for k, v in DEFAULT_WEIGHTS.items()}
        if sum(w.values()) == 0:
            w = DEFAULT_WEIGHTS
        tot = sum(w.values())
        w = {k: v / tot for k, v in w.items()}
        st.caption("Weights are normalised to sum to 1.")

if not sel_c or not sel_m:
    st.warning("Select at least one commodity and one market in the sidebar filters.")

if sel_c and sel_m:
    mask = prices["commodity"].isin(sel_c) & prices["market"].isin(sel_m) & prices["date"].between(d0, d1)
    if synthetic:
        comp = state.risk_components_raw(prices, rain, tuple(sorted(w.items())))
        cmask = comp["commodity"].isin(sel_c) & comp["market"].isin(sel_m) & comp["date"].between(d0, d1)
        comp_sel = comp[cmask]
    else:
        cmask = comp_all["commodity"].isin(sel_c) & comp_all["market"].isin(sel_m) & comp_all["date"].between(d0, d1)
        # weighted only for the filtered rows - keeps interactions fast and memory low (no extra copy)
        comp_sel = comp_all[cmask]
        comp_sel["risk_score"] = score_values(comp_sel, w)
else:
    mask = pd.Series(False, index=prices.index)
    comp_sel = comp_all.iloc[0:0] if not synthetic else pd.DataFrame()
st.session_state["bundle"] = {
    "prices": prices[mask], "all_prices": prices, "rain": rain[rain["date"].between(d0, d1)],
    "comp": comp_sel, "report": report, "synthetic": synthetic,
    "source": source, "weights": w, "range": (d0, d1)}
pg.run()
