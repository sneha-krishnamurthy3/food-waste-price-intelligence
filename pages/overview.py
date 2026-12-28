"""Overview: dashboard + project info, all in tabs."""
import streamlit as st

from src import sections, state

b = state.get()
st.title("📊 Overview")
state.banner()
st.caption("Wholesale mandi (market) prices, arrivals and surplus-risk intelligence for Karnataka. "
           "Open a commodity section in the top bar — 🥬 Vegetables · 🍎 Fruits · 🌾 Cereals & Others — "
           "for the full analysis of that group.")

tabs = st.tabs(["📈 Dashboard", "🧪 Data & Quality", "🗄️ SQL Explorer", "🎓 About the Project"], key="overview_tabs")
with tabs[0]:
    sections.dashboard(b)
with tabs[1]:
    sections.data_quality(b)
with tabs[2]:
    sections.sql_explorer(b)
with tabs[3]:
    sections.about(b)
