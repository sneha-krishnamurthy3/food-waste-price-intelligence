import sqlite3

import streamlit as st

from src import sql_store, state

b = state.get()
st.title("🗄️ SQL Explorer")
state.banner()
st.caption("Every number on this page comes from SQL running against a SQLite star schema built from the "
           "cleaned data. The queries live in `sql/03_analysis.sql`, not inside Python strings.")
prices, rain = b["all_prices"], b["rain"]
if prices.empty:
    st.warning("No data loaded.")
    st.stop()


@st.cache_resource(show_spinner="Building the SQLite warehouse…")
def _warehouse(fingerprint: str, _prices, _rain):
    return sql_store.build_database(_prices, _rain)


fingerprint = (f"{len(prices)}|{prices['date'].min()}|{prices['date'].max()}|"
               f"{prices['market'].nunique()}|{prices['commodity'].nunique()}|{len(rain)}")
conn = _warehouse(fingerprint, prices, rain)

tab_q, tab_schema, tab_run = st.tabs(["📋 Business questions", "🧱 Schema", "⌨️ Run your own SQL"])

with tab_q:
    catalog = sql_store.query_catalog()
    name = st.selectbox("Question", list(catalog))
    st.caption(catalog[name]["description"])
    st.code(catalog[name]["sql"], language="sql")
    try:
        df = sql_store.run(conn, catalog[name]["sql"])
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Download result (CSV)", df.to_csv(index=False),
                           f"sql_{name.lower().replace(' ', '_')}.csv", "text/csv")
    except sqlite3.Error as e:
        st.error(f"SQL error: {e}")

with tab_schema:
    st.dataframe(sql_store.schema_overview(conn), use_container_width=True, hide_index=True)
    with st.expander("Star schema (tables only)"):
        st.code("""dim_date ──┐            dim_market ──┐
           ├─ fact_price ──┘
dim_commodity ──┘
dim_date ── fact_rainfall (district)""", language="text")

with tab_run:
    q = st.text_area("SQL", "SELECT * FROM v_price_momentum LIMIT 20;", height=140)
    if st.button("▶️ Run query"):
        try:
            st.dataframe(sql_store.run(conn, q), use_container_width=True, hide_index=True)
        except sqlite3.Error as e:
            st.error(f"SQL error: {e}")
