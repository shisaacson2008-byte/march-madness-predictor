"""
pages/matchup.py
─────────────────────────────────────────────────────────────
Matchup Predictor Page

The main prediction interface. You pick two teams, enter
their seeds, and the model runs its full analysis.

Shows:
  - Win probability cards
  - Predicted score
  - Confidence tier
  - Efficiency metrics side-by-side
  - Recent trend summary
  - Top 5 reasons driving the prediction
  - Full model breakdown (transparency panel)
  - Upset alert if applicable
─────────────────────────────────────────────────────────────
"""

import streamlit as st
import plotly.graph_objects as go

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from data_sources.espn import fetch_recent_games, fetch_team_record
from data_sources.barttorvik import load_ratings_from_db, get_team_efficiency
from models.predictor import predict_matchup
from database.db import get_connection, is_data_fresh
from utils.logger import get_logger

logger = get_logger(__name__)


def render():
    st.title("⚔️  Matchup Predictor")
    st.caption("Enter any two teams and get a detailed win probability breakdown.")

    # ── Load efficiency data ───────────────────────────────
    ratings_cache = load_ratings_from_db()

    if not ratings_cache:
        st.warning(
            "⚠️ No efficiency data loaded. Go to **🏠 Home** and click **Refresh All Data** first.",
            icon="⚠️"
        )

    # ── Team Input Section ─────────────────────────────────
    st.subheader("Select Teams")
    col_a, col_vs, col_b = st.columns([5, 1, 5])

    with col_a:
        team_a_name = st.text_input(
            "Team A",
            placeholder="e.g. Duke",
            help="Type the full team name as it appears in Barttorvik (e.g. 'Duke', 'UConn', 'Houston')"
        )
        seed_a = st.number_input("Team A Seed", min_value=1, max_value=16, value=1, step=1)

    with col_vs:
        st.markdown("<br><br><br>", unsafe_allow_html=True)
        st.markdown("### VS")

    with col_b:
        team_b_name = st.text_input(
            "Team B",
            placeholder="e.g. Tennessee",
        )
        seed_b = st.number_input("Team B Seed", min_value=1, max_value=16, value=8, step=1)

    predict_btn = st.button("🔮 Predict Matchup", type="primary", use_container_width=True)

    # ── Run Prediction ─────────────────────────────────────
    if predict_btn:
        if not team_a_name or not team_b_name:
            st.error("Please enter both team names.")
            return

        with st.spinner(f"Analyzing {team_a_name} vs {team_b_name}..."):

            # Get efficiency ratings
            eff_a = get_team_efficiency(team_a_name, ratings_cache)
            eff_b = get_team_efficiency(team_b_name, ratings_cache)

            if not eff_a:
                st.warning(f"⚠️ Couldn't find efficiency data for '{team_a_name}'. "
                           "Check spelling or refresh data.")
            if not eff_b:
                st.warning(f"⚠️ Couldn't find efficiency data for '{team_b_name}'. "
                           "Check spelling or refresh data.")

            # Build minimal team dicts (no live ESPN call to save time)
            team_a = {"name": team_a_name, "wins": 25, "losses": 8}
            team_b = {"name": team_b_name, "wins": 22, "losses": 10}

            # Run prediction
            pred = predict_matchup(
                team_a       = team_a,
                team_b       = team_b,
                team_a_eff   = eff_a,
                team_b_eff   = eff_b,
                seed_a       = int(seed_a),
                seed_b       = int(seed_b),
            )

        _display_prediction(pred, team_a_name, team_b_name, eff_a, eff_b)


def _display_prediction(pred, name_a, name_b, eff_a, eff_b):
    """Render the full prediction results UI."""

    st.divider()

    # ── Upset Alert ───────────────────────────────────────
    if pred.get("is_upset"):
        st.warning(pred.get("upset_reason", "⚠️ Potential upset detected!"), icon="⚠️")

    # ── Data Warnings ─────────────────────────────────────
    for warning in pred.get("data_warnings", []):
        st.warning(warning)

    # ── Win Probability Cards ─────────────────────────────
    st.subheader("Win Probability")
    col1, col_mid, col2 = st.columns([4, 2, 4])

    prob_a = pred["prob_a"]
    prob_b = pred["prob_b"]
    winner = pred["predicted_winner"]

    with col1:
        is_winner_a = name_a == winner
        border = "3px solid #28a745" if is_winner_a else "1px solid #dee2e6"
        st.markdown(
            f"""
            <div style="border: {border}; border-radius: 12px; padding: 20px; text-align: center; background: {'#f0fff4' if is_winner_a else '#fff'}">
                <h2 style="margin:0">{name_a}</h2>
                <p style="font-size: 14px; color: gray; margin:4px 0">Seed #{pred.get('seed_a', '?') if hasattr(pred, 'seed_a') else '?'}</p>
                <h1 style="margin:8px 0; color: {'#28a745' if is_winner_a else '#333'}">{prob_a*100:.1f}%</h1>
                <p style="margin:0">Predicted Score: <strong>{pred.get('score_a', '–')}</strong></p>
                {'<p style="color:#28a745; font-weight:bold">🏆 PREDICTED WINNER</p>' if is_winner_a else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_mid:
        st.markdown("<br><br>", unsafe_allow_html=True)
        conf_color = {"High": "🟢", "Medium": "🟡", "Low": "🔴"}.get(pred["confidence"], "⚪")
        st.markdown(f"<div style='text-align:center'><h3>VS</h3><p>{conf_color} {pred['confidence']}<br>Confidence</p></div>",
                    unsafe_allow_html=True)

    with col2:
        is_winner_b = name_b == winner
        border = "3px solid #28a745" if is_winner_b else "1px solid #dee2e6"
        st.markdown(
            f"""
            <div style="border: {border}; border-radius: 12px; padding: 20px; text-align: center; background: {'#f0fff4' if is_winner_b else '#fff'}">
                <h2 style="margin:0">{name_b}</h2>
                <h1 style="margin:8px 0; color: {'#28a745' if is_winner_b else '#333'}">{prob_b*100:.1f}%</h1>
                <p style="margin:0">Predicted Score: <strong>{pred.get('score_b', '–')}</strong></p>
                {'<p style="color:#28a745; font-weight:bold">🏆 PREDICTED WINNER</p>' if is_winner_b else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ── Probability Bar ───────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    fig = go.Figure(go.Bar(
        x=[prob_a * 100, prob_b * 100],
        y=[name_a, name_b],
        orientation="h",
        marker_color=["#28a745" if name_a == winner else "#6c757d",
                      "#28a745" if name_b == winner else "#6c757d"],
        text=[f"{prob_a*100:.1f}%", f"{prob_b*100:.1f}%"],
        textposition="auto",
    ))
    fig.update_layout(
        height=150,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(range=[0, 100], title="Win Probability %"),
        yaxis=dict(title=""),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Efficiency Comparison ─────────────────────────────
    st.divider()
    st.subheader("📊 KenPom-Style Efficiency Metrics")

    if eff_a or eff_b:
        metrics = [
            ("Adj. Efficiency Margin", "adj_em", "Higher = better overall team"),
            ("Adj. Offensive Efficiency", "adj_o", "Points per 100 possessions (adjusted)"),
            ("Adj. Defensive Efficiency", "adj_d", "Lower = better defense"),
            ("Adjusted Tempo", "adj_t", "Possessions per 40 minutes"),
            ("Luck Factor", "luck", "How lucky/unlucky their record is"),
        ]
        col1, col2, col3 = st.columns([3, 2, 3])
        with col1:
            st.markdown(f"**{name_a}**")
        with col2:
            st.markdown("**Metric**")
        with col3:
            st.markdown(f"**{name_b}**")

        for label, key, tooltip in metrics:
            val_a = eff_a.get(key) if eff_a else None
            val_b = eff_b.get(key) if eff_b else None
            str_a = f"{val_a:.2f}" if val_a is not None else "N/A"
            str_b = f"{val_b:.2f}" if val_b is not None else "N/A"

            # Highlight the better value
            better_a = better_b = False
            if val_a is not None and val_b is not None:
                if key == "adj_d":  # lower is better for defense
                    better_a = val_a < val_b
                    better_b = val_b < val_a
                else:
                    better_a = val_a > val_b
                    better_b = val_b > val_a

            col1, col2, col3 = st.columns([3, 2, 3])
            with col1:
                color_a = "green" if better_a else ("black" if not better_b else "red")
                st.markdown(f"<span style='color:{color_a}; font-weight:{'bold' if better_a else 'normal'}'>{str_a}</span>",
                            unsafe_allow_html=True)
            with col2:
                st.caption(label)
            with col3:
                color_b = "green" if better_b else ("black" if not better_a else "red")
                st.markdown(f"<span style='color:{color_b}; font-weight:{'bold' if better_b else 'normal'}'>{str_b}</span>",
                            unsafe_allow_html=True)
    else:
        st.info("No efficiency data available. Refresh data on the Home page.")

    # ── Top Reasons ───────────────────────────────────────
    st.divider()
    st.subheader("🧠 Top Reasons for This Prediction")
    for i, reason in enumerate(pred.get("top_reasons", []), 1):
        st.markdown(f"**{i}.** {reason}")

    # ── Trend Summary ─────────────────────────────────────
    st.divider()
    st.subheader("📈 Recent Form Summary")
    col1, col2 = st.columns(2)
    with col1:
        t = pred.get("trend_a", {})
        st.markdown(f"**{name_a}**")
        st.metric("Last 5 Games", f"{t.get('last5_wins',0)}-{t.get('last5_losses',0)}")
        st.metric("Last 10 Games", f"{t.get('last10_wins',0)}-{t.get('last10_losses',0)}")
        st.metric("Avg Margin (L5)", f"{t.get('avg_margin_last5', 0):+.1f} pts")
        direction = t.get("trend_direction", "unknown")
        icon = {"improving": "📈", "declining": "📉", "stable": "➡️"}.get(direction, "❓")
        st.markdown(f"Trend: {icon} **{direction.title()}**")
    with col2:
        t = pred.get("trend_b", {})
        st.markdown(f"**{name_b}**")
        st.metric("Last 5 Games", f"{t.get('last5_wins',0)}-{t.get('last5_losses',0)}")
        st.metric("Last 10 Games", f"{t.get('last10_wins',0)}-{t.get('last10_losses',0)}")
        st.metric("Avg Margin (L5)", f"{t.get('avg_margin_last5', 0):+.1f} pts")
        direction = t.get("trend_direction", "unknown")
        icon = {"improving": "📈", "declining": "📉", "stable": "➡️"}.get(direction, "❓")
        st.markdown(f"Trend: {icon} **{direction.title()}**")

    # ── Model Breakdown ───────────────────────────────────
    st.divider()
    with st.expander("⚙️  Model Breakdown (Transparency Panel)"):
        st.caption(
            "This panel shows exactly how much each factor contributed "
            "to the prediction. Positive scores favor Team A; negative favor Team B."
        )
        breakdown = pred.get("breakdown", {})
        for factor, info in breakdown.items():
            label = factor.replace("_", " ").title()
            score = info.get("score_a", 0)
            weight = info.get("weight", 0)
            desc = info.get("description", "")
            bar_color = "normal" if score >= 0 else "inverse"
            col1, col2, col3 = st.columns([3, 1, 4])
            with col1:
                st.markdown(f"**{label}** (weight: {weight*100:.0f}%)")
                st.caption(desc)
            with col2:
                st.metric("Score", f"{score:+.3f}", delta_color=bar_color)
            with col3:
                st.progress(min(1.0, abs(score) / 0.15), text=f"{'▶ Team A' if score > 0 else '◀ Team B'}")

        st.caption(
            "⚠️ **Model Limitations:** This model uses efficiency ratings and recent form "
            "as proxies for team quality. It does not account for specific player matchups, "
            "coaching decisions, travel fatigue, or other intangibles. "
            "March Madness is famously unpredictable — use this as one data point among many."
        )
