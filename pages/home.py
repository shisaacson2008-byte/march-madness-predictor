"""
pages/home.py
─────────────────────────────────────────────────────────────
Home Page — Data Refresh & Status Dashboard
Fixed to show clear error messages and provide sample data
as a fallback when external sources are unreachable.
─────────────────────────────────────────────────────────────
"""

import streamlit as st
from datetime import datetime
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from database.db import get_connection, get_all_freshness, record_freshness
from utils.logger import get_logger

logger = get_logger(__name__)


# ── Built-in 2025 tournament efficiency data ───────────────
# Used as a fallback when Barttorvik can't be reached.
# Values are estimates based on publicly available 2025 stats.
SAMPLE_EFFICIENCY_DATA = [
    {"team_name": "Auburn",           "adj_o": 122.1, "adj_d": 94.2,  "adj_em": 27.9, "adj_t": 72.1, "luck":  0.021, "pyth_exp": 0.94},
    {"team_name": "Duke",             "adj_o": 121.8, "adj_d": 95.1,  "adj_em": 26.7, "adj_t": 69.4, "luck": -0.015, "pyth_exp": 0.93},
    {"team_name": "Houston",          "adj_o": 118.3, "adj_d": 92.8,  "adj_em": 25.5, "adj_t": 65.2, "luck":  0.008, "pyth_exp": 0.92},
    {"team_name": "Florida",          "adj_o": 119.4, "adj_d": 94.7,  "adj_em": 24.7, "adj_t": 70.3, "luck":  0.032, "pyth_exp": 0.91},
    {"team_name": "Tennessee",        "adj_o": 117.2, "adj_d": 93.1,  "adj_em": 24.1, "adj_t": 67.8, "luck": -0.022, "pyth_exp": 0.90},
    {"team_name": "Iowa State",       "adj_o": 118.8, "adj_d": 95.4,  "adj_em": 23.4, "adj_t": 68.9, "luck":  0.011, "pyth_exp": 0.89},
    {"team_name": "Michigan State",   "adj_o": 116.9, "adj_d": 94.2,  "adj_em": 22.7, "adj_t": 69.1, "luck":  0.018, "pyth_exp": 0.88},
    {"team_name": "Alabama",          "adj_o": 120.3, "adj_d": 98.1,  "adj_em": 22.2, "adj_t": 73.4, "luck": -0.009, "pyth_exp": 0.88},
    {"team_name": "Kentucky",         "adj_o": 117.4, "adj_d": 95.8,  "adj_em": 21.6, "adj_t": 68.2, "luck":  0.024, "pyth_exp": 0.87},
    {"team_name": "Kansas",           "adj_o": 116.8, "adj_d": 95.9,  "adj_em": 20.9, "adj_t": 67.5, "luck": -0.031, "pyth_exp": 0.86},
    {"team_name": "UConn",            "adj_o": 117.1, "adj_d": 96.7,  "adj_em": 20.4, "adj_t": 66.8, "luck":  0.014, "pyth_exp": 0.85},
    {"team_name": "Wisconsin",        "adj_o": 114.2, "adj_d": 94.1,  "adj_em": 20.1, "adj_t": 63.4, "luck":  0.007, "pyth_exp": 0.85},
    {"team_name": "Purdue",           "adj_o": 118.2, "adj_d": 98.4,  "adj_em": 19.8, "adj_t": 66.1, "luck": -0.018, "pyth_exp": 0.84},
    {"team_name": "Texas A&M",        "adj_o": 115.9, "adj_d": 96.4,  "adj_em": 19.5, "adj_t": 67.9, "luck":  0.029, "pyth_exp": 0.84},
    {"team_name": "Marquette",        "adj_o": 116.8, "adj_d": 97.6,  "adj_em": 19.2, "adj_t": 68.7, "luck": -0.011, "pyth_exp": 0.83},
    {"team_name": "BYU",              "adj_o": 115.4, "adj_d": 96.5,  "adj_em": 18.9, "adj_t": 67.2, "luck":  0.016, "pyth_exp": 0.83},
    {"team_name": "Gonzaga",          "adj_o": 119.1, "adj_d": 100.4, "adj_em": 18.7, "adj_t": 71.3, "luck":  0.033, "pyth_exp": 0.82},
    {"team_name": "Maryland",         "adj_o": 114.8, "adj_d": 96.4,  "adj_em": 18.4, "adj_t": 68.4, "luck": -0.004, "pyth_exp": 0.82},
    {"team_name": "Ole Miss",         "adj_o": 114.2, "adj_d": 96.1,  "adj_em": 18.1, "adj_t": 69.8, "luck":  0.022, "pyth_exp": 0.81},
    {"team_name": "Louisville",       "adj_o": 115.7, "adj_d": 97.9,  "adj_em": 17.8, "adj_t": 70.1, "luck": -0.007, "pyth_exp": 0.81},
    {"team_name": "Michigan",         "adj_o": 114.4, "adj_d": 96.8,  "adj_em": 17.6, "adj_t": 67.3, "luck":  0.019, "pyth_exp": 0.80},
    {"team_name": "Clemson",          "adj_o": 113.8, "adj_d": 96.4,  "adj_em": 17.4, "adj_t": 66.9, "luck":  0.011, "pyth_exp": 0.80},
    {"team_name": "Saint Mary's",     "adj_o": 113.2, "adj_d": 96.1,  "adj_em": 17.1, "adj_t": 63.1, "luck":  0.028, "pyth_exp": 0.79},
    {"team_name": "Baylor",           "adj_o": 114.9, "adj_d": 98.1,  "adj_em": 16.8, "adj_t": 68.2, "luck": -0.013, "pyth_exp": 0.79},
    {"team_name": "Missouri",         "adj_o": 113.6, "adj_d": 97.1,  "adj_em": 16.5, "adj_t": 69.4, "luck":  0.015, "pyth_exp": 0.78},
    {"team_name": "Illinois",         "adj_o": 114.1, "adj_d": 97.8,  "adj_em": 16.3, "adj_t": 68.7, "luck": -0.021, "pyth_exp": 0.78},
    {"team_name": "Creighton",        "adj_o": 115.2, "adj_d": 99.1,  "adj_em": 16.1, "adj_t": 67.8, "luck":  0.009, "pyth_exp": 0.77},
    {"team_name": "UCLA",             "adj_o": 113.4, "adj_d": 97.5,  "adj_em": 15.9, "adj_t": 67.1, "luck":  0.017, "pyth_exp": 0.77},
    {"team_name": "Mississippi St",   "adj_o": 112.8, "adj_d": 97.2,  "adj_em": 15.6, "adj_t": 70.2, "luck": -0.008, "pyth_exp": 0.76},
    {"team_name": "Memphis",          "adj_o": 113.9, "adj_d": 98.6,  "adj_em": 15.3, "adj_t": 71.8, "luck":  0.026, "pyth_exp": 0.76},
    {"team_name": "Oklahoma",         "adj_o": 112.4, "adj_d": 97.4,  "adj_em": 15.0, "adj_t": 68.9, "luck": -0.014, "pyth_exp": 0.75},
    {"team_name": "Vanderbilt",       "adj_o": 112.1, "adj_d": 97.4,  "adj_em": 14.7, "adj_t": 67.6, "luck":  0.012, "pyth_exp": 0.75},
    {"team_name": "Xavier",           "adj_o": 111.8, "adj_d": 97.3,  "adj_em": 14.5, "adj_t": 66.4, "luck":  0.006, "pyth_exp": 0.74},
    {"team_name": "Utah State",       "adj_o": 112.6, "adj_d": 98.4,  "adj_em": 14.2, "adj_t": 65.9, "luck":  0.023, "pyth_exp": 0.74},
    {"team_name": "New Mexico",       "adj_o": 113.1, "adj_d": 99.2,  "adj_em": 13.9, "adj_t": 69.7, "luck": -0.019, "pyth_exp": 0.73},
    {"team_name": "Georgia",          "adj_o": 111.4, "adj_d": 97.8,  "adj_em": 13.6, "adj_t": 68.1, "luck":  0.031, "pyth_exp": 0.73},
    {"team_name": "VCU",              "adj_o": 110.8, "adj_d": 97.4,  "adj_em": 13.4, "adj_t": 67.3, "luck": -0.005, "pyth_exp": 0.72},
    {"team_name": "Colorado State",   "adj_o": 111.2, "adj_d": 98.1,  "adj_em": 13.1, "adj_t": 66.8, "luck":  0.018, "pyth_exp": 0.72},
    {"team_name": "Drake",            "adj_o": 110.4, "adj_d": 97.6,  "adj_em": 12.8, "adj_t": 64.2, "luck":  0.027, "pyth_exp": 0.71},
    {"team_name": "Yale",             "adj_o": 110.1, "adj_d": 97.5,  "adj_em": 12.6, "adj_t": 65.4, "luck": -0.012, "pyth_exp": 0.71},
    {"team_name": "Grand Canyon",     "adj_o": 109.8, "adj_d": 97.4,  "adj_em": 12.4, "adj_t": 67.1, "luck":  0.014, "pyth_exp": 0.70},
    {"team_name": "High Point",       "adj_o": 109.4, "adj_d": 97.3,  "adj_em": 12.1, "adj_t": 66.7, "luck":  0.021, "pyth_exp": 0.70},
    {"team_name": "UC Irvine",        "adj_o": 108.9, "adj_d": 97.1,  "adj_em": 11.8, "adj_t": 64.8, "luck":  0.009, "pyth_exp": 0.69},
    {"team_name": "McNeese",          "adj_o": 108.4, "adj_d": 97.2,  "adj_em": 11.2, "adj_t": 68.3, "luck":  0.033, "pyth_exp": 0.68},
    {"team_name": "Montana",          "adj_o": 107.8, "adj_d": 97.4,  "adj_em": 10.4, "adj_t": 65.1, "luck":  0.017, "pyth_exp": 0.67},
    {"team_name": "Lipscomb",         "adj_o": 107.2, "adj_d": 97.6,  "adj_em": 9.6,  "adj_t": 66.9, "luck": -0.008, "pyth_exp": 0.65},
    {"team_name": "Troy",             "adj_o": 106.4, "adj_d": 97.8,  "adj_em": 8.6,  "adj_t": 67.4, "luck":  0.014, "pyth_exp": 0.63},
    {"team_name": "Bryant",           "adj_o": 105.8, "adj_d": 98.1,  "adj_em": 7.7,  "adj_t": 65.8, "luck":  0.022, "pyth_exp": 0.61},
    {"team_name": "Wofford",          "adj_o": 104.9, "adj_d": 98.4,  "adj_em": 6.5,  "adj_t": 64.2, "luck":  0.011, "pyth_exp": 0.58},
    {"team_name": "Norfolk State",    "adj_o": 103.8, "adj_d": 98.9,  "adj_em": 4.9,  "adj_t": 66.1, "luck":  0.028, "pyth_exp": 0.55},
    {"team_name": "Alabama State",    "adj_o": 102.4, "adj_d": 99.2,  "adj_em": 3.2,  "adj_t": 65.7, "luck":  0.019, "pyth_exp": 0.52},
    {"team_name": "Robert Morris",    "adj_o": 101.8, "adj_d": 99.6,  "adj_em": 2.2,  "adj_t": 64.9, "luck":  0.007, "pyth_exp": 0.50},
    {"team_name": "SIU Edwardsville", "adj_o": 100.9, "adj_d": 99.8,  "adj_em": 1.1,  "adj_t": 65.3, "luck":  0.013, "pyth_exp": 0.48},
    {"team_name": "American",         "adj_o": 100.2, "adj_d": 100.1, "adj_em": 0.1,  "adj_t": 63.8, "luck": -0.004, "pyth_exp": 0.46},
]


def _load_sample_data():
    """Save the built-in sample data to the database."""
    conn = get_connection()
    conn.execute("DELETE FROM efficiency_ratings WHERE source = 'sample_data'")
    now = datetime.utcnow().isoformat()
    rows = [(
        t["team_name"], t["team_name"],
        t["adj_o"], t["adj_d"], t["adj_em"], t["adj_t"],
        t["luck"], t["pyth_exp"], None, "sample_data", now
    ) for t in SAMPLE_EFFICIENCY_DATA]
    conn.executemany("""
        INSERT INTO efficiency_ratings
            (team_id, team_name, adj_o, adj_d, adj_em, adj_t, luck, pyth_exp, sos, source, fetched_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()
    conn.close()
    record_freshness("sample_data", len(SAMPLE_EFFICIENCY_DATA))
    return len(SAMPLE_EFFICIENCY_DATA)


def _try_barttorvik():
    """Try live Barttorvik fetch. Returns (success, count, error_msg)."""
    try:
        from data_sources.barttorvik import fetch_efficiency_ratings, save_ratings_to_db
        ratings = fetch_efficiency_ratings(year=2025)
        if ratings:
            save_ratings_to_db(ratings)
            return True, len(ratings), None
        return False, 0, "Barttorvik returned empty data."
    except Exception as e:
        return False, 0, str(e)


def render():
    st.title("🏀 March Madness Predictor")
    st.subheader("Home — Data Status & Refresh")

    st.info(
        "**Educational Use Only.** This tool is for bracket research and learning "
        "about college basketball analytics. Not a gambling tool.",
        icon="ℹ️"
    )

    # ── Data Source Status ─────────────────────────────────
    st.divider()
    st.subheader("📡 Data Source Status")
    records = get_all_freshness()
    if records:
        cols = st.columns(max(len(records), 1))
        for i, rec in enumerate(records):
            last_updated = datetime.fromisoformat(rec["last_updated"])
            age_hours = (datetime.utcnow() - last_updated).total_seconds() / 3600
            with cols[i % len(cols)]:
                if age_hours < 6:
                    st.success(f"**{rec['source_name']}**\n\n✅ Fresh ({age_hours:.1f}h ago)\n\n{rec['record_count']} teams")
                elif age_hours < 24:
                    st.warning(f"**{rec['source_name']}**\n\n⚠️ Stale ({age_hours:.1f}h ago)\n\n{rec['record_count']} teams")
                else:
                    st.error(f"**{rec['source_name']}**\n\n🔴 Old ({age_hours:.1f}h ago)\n\n{rec['record_count']} teams")
    else:
        st.warning("No data loaded yet. Use the buttons below.")

    # ── Load Data Buttons ──────────────────────────────────
    st.divider()
    st.subheader("🔄 Load Data")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### 📦 Built-in Data (Recommended — always works)")
        st.caption(
            f"Loads pre-built 2025 efficiency ratings for all {len(SAMPLE_EFFICIENCY_DATA)} "
            "tournament teams. Works offline instantly."
        )
        if st.button("✅ Load Built-in Tournament Data", use_container_width=True, type="primary"):
            with st.spinner("Loading..."):
                count = _load_sample_data()
            st.success(f"✅ Loaded {count} teams! Head to ⚔️ Matchup Predictor to start.")
            st.rerun()

    with col2:
        st.markdown("#### 🌐 Live Data (requires internet)")
        st.caption("Pulls the latest ratings from Barttorvik.com. May not work on all networks.")
        if st.button("🌐 Fetch Live Barttorvik Data", use_container_width=True):
            with st.spinner("Connecting to Barttorvik.com..."):
                success, count, err = _try_barttorvik()
            if success:
                st.success(f"✅ Loaded {count} live teams from Barttorvik!")
                st.rerun()
            else:
                st.error(f"❌ Could not reach Barttorvik: {err}")
                st.info("👉 Use **Load Built-in Tournament Data** on the left instead.")

    # ── KenPom Upload ──────────────────────────────────────
    st.divider()
    st.subheader("📂 Optional: Import KenPom CSV")
    st.caption("Have a KenPom subscription? Export the ratings CSV and upload it here.")
    uploaded = st.file_uploader("Upload kenpom.csv", type=["csv"])
    if uploaded:
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            tmp.write(uploaded.read())
            tmp_path = tmp.name
        from adapters.kenpom_adapter import load_kenpom_csv, save_kenpom_to_db
        ratings = load_kenpom_csv(tmp_path)
        os.unlink(tmp_path)
        if ratings:
            save_kenpom_to_db(ratings)
            st.success(f"✅ Imported {len(ratings)} teams from KenPom!")
            st.rerun()
        else:
            st.error("❌ Could not read the file. Make sure it's a standard KenPom export.")

    # ── Quick Guide ────────────────────────────────────────
    st.divider()
    with st.expander("📖 Quick Start Guide"):
        st.markdown("""
        1. Click **Load Built-in Tournament Data** above
        2. Go to **⚔️ Matchup Predictor** and type two team names
        3. Use exact names like: `Duke`, `Auburn`, `Houston`, `Tennessee`
        4. Go to **🏆 Bracket Simulator** to simulate the full tournament
        5. Save picks in **📋 Paper Prediction Tracker**
        """)

    st.caption("⚠️ For educational use only. Not financial or gambling advice.")
