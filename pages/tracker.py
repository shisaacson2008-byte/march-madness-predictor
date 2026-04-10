"""
pages/tracker.py — Paper Prediction Tracker
"""
import streamlit as st
import json
from datetime import datetime
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from database.db import get_connection


def render():
    st.title("📋 Paper Prediction Tracker")
    st.caption(
        "Track your bracket picks and compare them to actual results. "
        "For educational and entertainment purposes only."
    )

    # ── Save a Pick ───────────────────────────────────────
    st.subheader("➕ Record a Prediction")
    col1, col2 = st.columns(2)
    with col1:
        team_a = st.text_input("Team A")
        prob_a = st.slider("Team A Win Probability", 0, 100, 50)
    with col2:
        team_b = st.text_input("Team B")
        prob_b = 100 - prob_a

    pick   = st.selectbox("Your Pick (predicted winner)", [team_a or "Team A", team_b or "Team B"])
    conf   = st.selectbox("Confidence", ["Low", "Medium", "High"])
    reason = st.text_area("Your reasoning (optional)", placeholder="Why do you like this team?")

    if st.button("💾 Save Prediction", type="primary"):
        if team_a and team_b:
            conn = get_connection()
            conn.execute("""
                INSERT INTO predictions
                    (team_a, team_b, team_a_prob, team_b_prob, predicted_win, confidence, top_reasons, model_weights, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                team_a, team_b,
                prob_a / 100, prob_b / 100,
                pick, conf,
                json.dumps([reason] if reason else []),
                json.dumps({}),
                datetime.utcnow().isoformat(),
            ))
            conn.commit()
            conn.close()
            st.success(f"✅ Saved prediction: {pick} wins!")
        else:
            st.error("Please enter both team names.")

    # ── Past Predictions ──────────────────────────────────
    st.divider()
    st.subheader("📜 Saved Predictions")

    conn = get_connection()
    rows = conn.execute("SELECT * FROM predictions ORDER BY created_at DESC LIMIT 50").fetchall()
    conn.close()

    if not rows:
        st.info("No predictions saved yet. Make your first pick above!")
        return

    for row in rows:
        r = dict(row)
        reasons = json.loads(r.get("top_reasons") or "[]")
        conf_icon = {"High": "🟢", "Medium": "🟡", "Low": "🔴"}.get(r["confidence"], "⚪")
        with st.container():
            col1, col2, col3 = st.columns([4, 2, 2])
            with col1:
                st.markdown(
                    f"**{r['team_a']}** ({r['team_a_prob']*100:.0f}%) vs "
                    f"**{r['team_b']}** ({r['team_b_prob']*100:.0f}%)"
                )
                st.caption(f"Pick: 🏆 {r['predicted_win']}")
                if reasons and reasons[0]:
                    st.caption(f"Reason: {reasons[0]}")
            with col2:
                st.markdown(f"{conf_icon} {r['confidence']} confidence")
            with col3:
                st.caption(r["created_at"][:10])
        st.divider()
