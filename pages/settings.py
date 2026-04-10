"""
pages/settings.py — Model Settings Page
─────────────────────────────────────────────────────────────
Lets you adjust model weights, view config, and reset defaults.
Changes are saved to session state and used in predictions.
─────────────────────────────────────────────────────────────
"""
import streamlit as st
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import MODEL_WEIGHTS, DATA_FRESHNESS_HOURS, CONFIDENCE_HIGH, CONFIDENCE_MEDIUM


def render():
    st.title("⚙️  Model Settings")
    st.caption(
        "Adjust how much each factor influences the win probability calculation. "
        "Weights must add up to 1.0. Changes apply to all predictions in this session."
    )

    st.info(
        "**What are weights?** Each factor (efficiency, recent form, injuries, etc.) "
        "gets a weight that controls how much it moves the final prediction. "
        "A weight of 0.35 means that factor contributes 35% of the model's decision.",
        icon="ℹ️"
    )

    # ── Load current weights (session or defaults) ─────────
    if "model_weights" not in st.session_state:
        st.session_state["model_weights"] = MODEL_WEIGHTS.copy()

    weights = st.session_state["model_weights"]

    st.divider()
    st.subheader("🎛️ Factor Weights")

    # Sliders for each weight
    new_weights = {}

    col1, col2 = st.columns([3, 1])
    with col1:
        new_weights["adj_efficiency_margin"] = st.slider(
            "📊 Adjusted Efficiency Margin (KenPom-style net rating)",
            min_value=0.0, max_value=0.60,
            value=float(weights.get("adj_efficiency_margin", 0.35)),
            step=0.05,
            help="The strongest single predictor of team quality. Based on AdjO - AdjD."
        )
        new_weights["recent_form_5"] = st.slider(
            "🔥 Recent Form — Last 5 Games",
            min_value=0.0, max_value=0.40,
            value=float(weights.get("recent_form_5", 0.20)),
            step=0.05,
            help="How the team has performed in their most recent 5 games."
        )
        new_weights["recent_form_10"] = st.slider(
            "📈 Recent Form — Last 10 Games",
            min_value=0.0, max_value=0.30,
            value=float(weights.get("recent_form_10", 0.15)),
            step=0.05,
            help="Medium-term trend over the last 10 games."
        )
        new_weights["matchup_edge"] = st.slider(
            "⚔️  Matchup Edge (AdjO vs AdjD)",
            min_value=0.0, max_value=0.30,
            value=float(weights.get("matchup_edge", 0.15)),
            step=0.05,
            help="How well Team A's offense matches up against Team B's defense, and vice versa."
        )
        new_weights["opponent_quality"] = st.slider(
            "💪 Opponent Quality / Seed",
            min_value=0.0, max_value=0.20,
            value=float(weights.get("opponent_quality", 0.10)),
            step=0.05,
            help="Tournament seeding and win percentage as a quality signal."
        )
        new_weights["injury_factor"] = st.slider(
            "🏥 Injury / Availability Factor",
            min_value=0.0, max_value=0.15,
            value=float(weights.get("injury_factor", 0.05)),
            step=0.05,
            help="Penalty applied when players are listed as out or questionable."
        )

    # ── Weight total check ─────────────────────────────────
    total = round(sum(new_weights.values()), 2)
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        if abs(total - 1.0) < 0.01:
            st.success(f"✅ Total: **{total:.2f}**\n\nWeights are balanced!")
        elif total > 1.0:
            st.error(f"❌ Total: **{total:.2f}**\n\nOver 1.0 — reduce some weights.")
        else:
            st.warning(f"⚠️ Total: **{total:.2f}**\n\nUnder 1.0 — increase some weights.")

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("💾 Save Weights", type="primary", use_container_width=True):
            if abs(total - 1.0) < 0.02:
                # Normalize to exactly 1.0
                factor = 1.0 / total
                normalized = {k: round(v * factor, 4) for k, v in new_weights.items()}
                st.session_state["model_weights"] = normalized
                st.success("✅ Weights saved for this session!")
            else:
                st.error("Weights must add up to approximately 1.0 before saving.")

    with col2:
        if st.button("🔄 Reset to Defaults", use_container_width=True):
            st.session_state["model_weights"] = MODEL_WEIGHTS.copy()
            st.success("Reset to default weights.")
            st.rerun()

    # ── Freshness Settings ─────────────────────────────────
    st.divider()
    st.subheader("🕐 Data Freshness Settings")
    st.markdown(f"**Current freshness threshold:** {DATA_FRESHNESS_HOURS} hours")
    st.caption(
        "Data older than this will show a warning. "
        "To change this, edit `DATA_FRESHNESS_HOURS` in your `.env` file."
    )

    # ── Confidence Settings ────────────────────────────────
    st.divider()
    st.subheader("🎯 Confidence Tier Thresholds")
    st.markdown(
        f"- 🟢 **High Confidence:** Win probability ≥ {CONFIDENCE_HIGH*100:.0f}%\n"
        f"- 🟡 **Medium Confidence:** Win probability ≥ {CONFIDENCE_MEDIUM*100:.0f}%\n"
        f"- 🔴 **Low Confidence:** Win probability < {CONFIDENCE_MEDIUM*100:.0f}%"
    )
    st.caption("To change these thresholds, edit `CONFIDENCE_HIGH` and `CONFIDENCE_MEDIUM` in `config.py`.")

    # ── Model Philosophy ───────────────────────────────────
    st.divider()
    st.subheader("📖 Model Philosophy & Limitations")
    with st.expander("Read before using predictions"):
        st.markdown("""
        ### How the Model Works

        The prediction model combines multiple factors using a weighted sum,
        then converts the result to a win probability using a logistic (sigmoid) function.

        **Formula (simplified):**
        ```
        composite_score = Σ (factor_value × factor_weight)
        win_probability = 1 / (1 + e^(-composite_score × 3))
        ```

        ### Known Limitations

        1. **No play-by-play data** — The model uses season-level efficiency metrics,
           not possession-by-possession matchup data.
        2. **Injury data is approximate** — We use ESPN news feeds which may lag reality.
        3. **Barttorvik metrics** are excellent but not identical to KenPom.
           Minor differences exist in how adjustments are calculated.
        4. **March Madness is special** — The tournament environment (neutral courts,
           single-elimination pressure, conference-vs-conference mismatches) introduces
           variance that no model fully captures.
        5. **Upset probability** is estimated, not precisely calibrated. The historical
           rates used are based on 1985–2024 tournament data.

        ### How to Use This Responsibly

        - Treat outputs as **one data point among many**, not as ground truth.
        - Always check multiple sources before forming a bracket opinion.
        - The **High confidence** tier is still wrong ~30% of the time.
        - **Never use this for gambling decisions.**

        ### Why We Show Everything

        Transparency is a core design principle. You can see every weight, every
        contributing factor, every data source, and how old each piece of data is.
        A model you can't inspect is a model you can't trust.
        """)
