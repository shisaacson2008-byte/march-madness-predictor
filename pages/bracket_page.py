"""
pages/bracket_page.py
─────────────────────────────────────────────────────────────
Bracket Simulator Page
─────────────────────────────────────────────────────────────
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from models.bracket import simulate_bracket, DEFAULT_2025_BRACKET
from data_sources.barttorvik import load_ratings_from_db
from utils.logger import get_logger

logger = get_logger(__name__)


def render():
    st.title("🏆 Bracket Simulator")
    st.caption(
        "Simulates the full 64-team NCAA Tournament using the prediction model. "
        "This is a paper bracket tool — for educational use only."
    )

    ratings_cache = load_ratings_from_db()
    if not ratings_cache:
        st.warning("⚠️ No efficiency data loaded. Go to Home and click Refresh All Data first.")
        return

    st.info(
        f"Loaded efficiency data for **{len(ratings_cache)} teams**. "
        "The bracket uses seed-based estimates for teams without live records.",
        icon="📊"
    )

    if st.button("🚀 Simulate Full Bracket", type="primary", use_container_width=True):
        with st.spinner("Simulating all 63 games..."):
            results = simulate_bracket(
                bracket=DEFAULT_2025_BRACKET,
                efficiency_ratings=ratings_cache,
            )
            st.session_state["bracket_results"] = results
            st.success("✅ Bracket simulation complete!")

    if "bracket_results" not in st.session_state:
        st.caption("Click the button above to run the simulation.")
        return

    results = st.session_state["bracket_results"]

    # ── Champion Banner ───────────────────────────────────
    champ = results.get("champion", {})
    st.markdown(
        f"""
        <div style="background: linear-gradient(135deg, #FFD700, #FFA500); border-radius: 16px;
                    padding: 24px; text-align: center; margin: 16px 0;">
            <h1>🏆 Predicted Champion</h1>
            <h2>{champ.get('name', 'TBD')} — #{champ.get('seed', '?')} Seed</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Final Four ────────────────────────────────────────
    st.subheader("🎉 Final Four")
    ff = results.get("final_four", [])
    cols = st.columns(4)
    for i, team in enumerate(ff):
        with cols[i]:
            st.markdown(
                f"""
                <div style="border: 2px solid #007bff; border-radius: 8px; padding: 12px; text-align:center;">
                    <h4>{team.get('name','TBD')}</h4>
                    <p>Seed #{team.get('seed','?')}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # ── Region Results ────────────────────────────────────
    st.divider()
    st.subheader("📋 Round-by-Round Results")

    for region, rounds in results.get("region_results", {}).items():
        with st.expander(f"🌎 {region} Region"):
            for rnd in rounds:
                st.markdown(f"**{rnd['round']}**")
                for game in rnd["games"]:
                    upset_tag = " ⚠️ UPSET" if game.get("is_upset") else ""
                    winner_str = f"✅ **{game['winner']}** (#{game['winner_seed']})"
                    loser = game["team_b"] if game["winner"] == game["team_a"] else game["team_a"]
                    loser_seed = game["seed_b"] if game["winner"] == game["team_a"] else game["seed_a"]
                    prob_w = max(game["prob_a"], game["prob_b"])
                    st.markdown(
                        f"  - #{game['seed_a']} {game['team_a']} vs #{game['seed_b']} {game['team_b']} "
                        f"→ {winner_str} ({prob_w*100:.0f}%){upset_tag}"
                    )
                st.markdown("---")

    # ── Upset Summary ─────────────────────────────────────
    total_upsets = results.get("total_upsets", 0)
    st.info(f"**Total upsets predicted:** {total_upsets} games out of {len(results.get('all_games',[]))}")

    st.caption(
        "⚠️ Remember: March Madness is notoriously unpredictable. "
        "This simulation is a starting point for bracket research, not a guarantee."
    )
