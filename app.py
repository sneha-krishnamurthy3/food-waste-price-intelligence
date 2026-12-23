"""Food Waste and Price Intelligence: An AI-Assisted Agricultural Market Analysis and Early Warning System.  Run:  streamlit run app.py"""
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from src import data_collection as dc
from src.config import DEFAULT_WEIGHTS
from src.risk_scoring import LABELS
from src import state

st.set_page_config(page_title="Food Waste and Price Intelligence", page_icon="🌾", layout="wide")
st.markdown("""<style>
[data-testid="stMetricValue"]{font-size:1.3rem;overflow-wrap:break-word}
[data-testid="stMetricLabel"]{overflow-wrap:break-word}
[data-testid="stMetricValue"] .stMarkdownEllipsis,[data-testid="stMetricLabel"] .stMarkdownEllipsis,
[data-testid="stMetricValue"] p,[data-testid="stMetricLabel"] p{
  white-space:normal !important;overflow:visible !important;text-overflow:clip !important}
.block-container{padding-top:1.6rem}
/* the hover toolbar overlaps long chart titles at narrow widths; drag-zoom + double-click reset still work */
.modebar{display:none !important}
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
    with st.expander("🔍 Page zoom"):
        zoom = st.slider("Zoom the page", 50, 400, 100, 5, format="%d%%",
                         help="Scales the main page - text, charts and tables together - like browser zoom. "
                              "The sidebar stays fixed so this control is always reachable. At high zoom "
                              "the layout stacks automatically. In a normal browser, Ctrl +/- also works.")
    st.markdown(f"<style>[data-testid='stMain'] {{ zoom: {zoom / 100:.2f}; }}</style>", unsafe_allow_html=True)
    # Trackpad pinch arrives as Ctrl+wheel in Chromium; forward it to the page zoom.
    # The sidebar slider stays the default control; a pinch overrides it until reload.
    components.html("""
<script>
(function () {
  const doc = window.parent.document, KEY = "fwp_pinch_zoom";
  const main = () => doc.querySelector("[data-testid='stMain']");
  if (!window.parent.__fwpPinch) {
    window.parent.__fwpPinch = true;
    doc.addEventListener("wheel", (e) => {
      if (!e.ctrlKey) return;
      e.preventDefault();
      const z = Math.min(4, Math.max(0.5,
        parseFloat(localStorage.getItem(KEY) || "1") * (e.deltaY < 0 ? 1.1 : 0.9)));
      localStorage.setItem(KEY, z);
      const m = main();
      if (m) m.style.zoom = z;
    }, { passive: false });
  }
})();
</script>""", height=0)
    if zoom > 110:  # CSS zoom does not trigger media queries, so stack the columns explicitly
        st.markdown("""<style>
        [data-testid='stMain'] [data-testid='stHorizontalBlock']{flex-wrap:wrap}
        [data-testid='stMain'] [data-testid='stHorizontalBlock'] > [data-testid='stColumn'],
        [data-testid='stMain'] [data-testid='stHorizontalBlock'] > [data-testid='column']{min-width:100% !important;flex:1 1 100% !important}
        </style>""", unsafe_allow_html=True)
    try:
        if dc.has_raw_prices():
            rp, rr = dc.load_raw_folder()
            synthetic, source = False, "data/raw: " + ", ".join(sorted(rp["source"].dropna().unique())[:5])
        else:
            rp, rr = dc.load_sample()
            synthetic, source = True, "SYNTHETIC SAMPLE (not government data)"
    except Exception as e:
        st.error(f"Could not load data: {e}")
        st.stop()

    prices, rain, report = state.prepare(rp, rr)
    if prices.empty:
        st.error("No valid rows after cleaning.")
        st.stop()

    st.subheader("Filters")
    coms = sorted(prices["commodity"].unique())
    mkts = sorted(prices["market"].unique())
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
    st.warning("Select at least one commodity and one market.")
    st.stop()

comp = state.risk_components(prices, rain, tuple(sorted(w.items())))
mask = prices["commodity"].isin(sel_c) & prices["market"].isin(sel_m) & prices["date"].between(d0, d1)
cmask = comp["commodity"].isin(sel_c) & comp["market"].isin(sel_m) & comp["date"].between(d0, d1) if not comp.empty else []
st.session_state["bundle"] = {
    "prices": prices[mask], "all_prices": prices, "rain": rain[rain["date"].between(d0, d1)],
    "comp": comp[cmask] if not comp.empty else comp, "report": report, "synthetic": synthetic,
    "source": source, "weights": w, "range": (d0, d1)}

pg = st.navigation([
    st.Page("pages/overview.py", title="Overview", icon="📊", default=True),
    st.Page("pages/commodity_intelligence.py", title="Commodity Intelligence", icon="🥕"),
    st.Page("pages/surplus_risk.py", title="Surplus & Wastage Risk", icon="⚠️"),
    st.Page("pages/price_forecasting.py", title="Price Forecasting", icon="📈"),
    st.Page("pages/weather_analysis.py", title="Weather & Seasonality", icon="🌧️"),
    st.Page("pages/market_comparison.py", title="Market Comparison", icon="🏪"),
    st.Page("pages/insights.py", title="Insights & Recommendations", icon="💡"),
    st.Page("pages/data_quality.py", title="Data & Quality", icon="🧪"),
    st.Page("pages/sql_explorer.py", title="SQL Explorer", icon="🗄️"),
    st.Page("pages/about.py", title="About the Project", icon="🎓"),
])
pg.run()
