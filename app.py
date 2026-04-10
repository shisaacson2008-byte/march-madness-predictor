"""
app.py
─────────────────────────────────────────────────────────────
Main Streamlit App — Entry Point

Run with:
    streamlit run app.py

This file sets up the Streamlit page, sidebar navigation,
and routes you to the correct page module.
─────────────────────────────────────────────────────────────
"""

import streamlit as st
import os, sys

# Make sure all our modules are findable
# This adds the project root folder to Python's search path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import APP_TITLE, APP_ICON
from database.db import initialize_db
from utils.logger import get_logger

logger = get_logger(__name__)

# ── Page Setup ─────────────────────────────────────────────
st.set_page_config(
    page_title = APP_TITLE,
    page_icon  = APP_ICON,
    layout     = "wide",
    initial_sidebar_state = "expanded",
)

# Initialize the database on first run
initialize_db()

# ── Sidebar Navigation ─────────────────────────────────────
st.sidebar.title(f"{APP_ICON} March Madness Predictor")
st.sidebar.caption("For educational bracket research only.\nNot for gambling use.")
st.sidebar.divider()

PAGE_OPTIONS = {
    "🏠 Home / Data Refresh":      "home",
    "⚔️  Matchup Predictor":        "matchup",
    "📊 Team Comparison":           "comparison",
    "🏆 Bracket Simulator":         "bracket",
    "📋 Paper Prediction Tracker":  "tracker",
    "⚙️  Model Settings":            "settings",
}

selection = st.sidebar.radio("Navigate to:", list(PAGE_OPTIONS.keys()))
page_key  = PAGE_OPTIONS[selection]

# ── Freshness Panel in Sidebar ─────────────────────────────
st.sidebar.divider()
st.sidebar.subheader("📡 Data Freshness")

from database.db import get_all_freshness
from datetime import datetime, timedelta

freshness_records = get_all_freshness()
if freshness_records:
    for rec in freshness_records:
        last_updated = datetime.fromisoformat(rec["last_updated"])
        age_hours    = (datetime.utcnow() - last_updated).total_seconds() / 3600
        age_str      = f"{age_hours:.1f}h ago"

        if age_hours < 6:
            icon = "🟢"
        elif age_hours < 24:
            icon = "🟡"
        else:
            icon = "🔴"

        st.sidebar.caption(f"{icon} **{rec['source_name']}**: {age_str} ({rec['record_count']} records)")
else:
    st.sidebar.caption("⚪ No data loaded yet. Visit Home to refresh.")

st.sidebar.divider()
st.sidebar.caption("⚠️ Model predictions carry uncertainty.\nAlways verify with multiple sources.\nThis is NOT gambling advice.")

# ── Route to Page ──────────────────────────────────────────
if page_key == "home":
    from pages.home import render
    render()
elif page_key == "matchup":
    from pages.matchup import render
    render()
elif page_key == "comparison":
    from pages.comparison import render
    render()
elif page_key == "bracket":
    from pages.bracket_page import render
    render()
elif page_key == "tracker":
    from pages.tracker import render
    render()
elif page_key == "settings":
    from pages.settings import render
    render()
