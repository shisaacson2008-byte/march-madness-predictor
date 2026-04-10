"""
pages/comparison.py — Team Comparison Page
"""
import streamlit as st
import plotly.graph_objects as go
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from data_sources.barttorvik import load_ratings_from_db, get_team_efficiency


def render():
    st.title("📊 Team Comparison")
    st.caption("Side-by-side KenPom-style metric comparison for any two teams.")

    ratings_cache = load_ratings_from_db()
    if not ratings_cache:
        st.warning("⚠️ No data loaded. Go to Home and refresh data first.")
        return

    col1, col2 = st.columns(2)
    with col1:
        team_a = st.text_input("Team A", placeholder="e.g. Auburn")
    with col2:
        team_b = st.text_input("Team B", placeholder="e.g. Houston")

    if st.button("Compare Teams", type="primary") and team_a and team_b:
        eff_a = get_team_efficiency(team_a, ratings_cache)
        eff_b = get_team_efficiency(team_b, ratings_cache)

        if not eff_a and not eff_b:
            st.error("Neither team found in the database. Check spelling and refresh data.")
            return

        metrics = ["adj_em", "adj_o", "adj_d", "adj_t", "luck"]
        labels  = ["Adj. Eff. Margin", "Adj. Offense", "Adj. Defense", "Tempo", "Luck"]

        vals_a = [eff_a.get(m) if eff_a else None for m in metrics]
        vals_b = [eff_b.get(m) if eff_b else None for m in metrics]

        # Radar chart
        fig = go.Figure()
        if all(v is not None for v in vals_a):
            fig.add_trace(go.Scatterpolar(
                r=vals_a, theta=labels, fill="toself", name=team_a
            ))
        if all(v is not None for v in vals_b):
            fig.add_trace(go.Scatterpolar(
                r=vals_b, theta=labels, fill="toself", name=team_b
            ))

        fig.update_layout(
            polar=dict(radialaxis=dict(visible=True)),
            showlegend=True,
            title=f"{team_a} vs {team_b} — Efficiency Radar"
        )
        st.plotly_chart(fig, use_container_width=True)

        # Table
        st.subheader("Metric Table")
        col1, col2, col3 = st.columns([3, 2, 2])
        with col1: st.markdown("**Metric**")
        with col2: st.markdown(f"**{team_a}**")
        with col3: st.markdown(f"**{team_b}**")

        for label, key in zip(labels, metrics):
            va = eff_a.get(key) if eff_a else None
            vb = eff_b.get(key) if eff_b else None
            col1, col2, col3 = st.columns([3, 2, 2])
            with col1: st.text(label)
            with col2: st.text(f"{va:.2f}" if va is not None else "N/A")
            with col3: st.text(f"{vb:.2f}" if vb is not None else "N/A")
