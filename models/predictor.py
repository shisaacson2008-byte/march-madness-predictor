"""
models/predictor.py
─────────────────────────────────────────────────────────────
Core Prediction Model

This is the brain of the app. It takes all the data we've
gathered — efficiency ratings, recent form, matchup edges,
injuries — and combines them into a single win probability
for each team.

MODEL DESIGN (transparent and explainable):
  1. Start with KenPom-style Adjusted Efficiency Margin
     as the base team strength difference
  2. Adjust for matchup-specific offense vs defense edges
  3. Adjust for recent form (last 5 and last 10 games)
  4. Apply injury / availability penalty
  5. Apply opponent quality factor
  6. Convert final composite score → win probability
     using a calibrated logistic function

Every weight is configurable in the settings panel.
─────────────────────────────────────────────────────────────
"""

import math
from typing import Optional
from datetime import datetime

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import MODEL_WEIGHTS, CONFIDENCE_HIGH, CONFIDENCE_MEDIUM, UPSET_THRESHOLD
from features.trend_engine import compute_trend_score, compute_matchup_edge
from utils.logger import get_logger

logger = get_logger(__name__)


def predict_matchup(
    team_a: dict,
    team_b: dict,
    team_a_eff: dict = None,
    team_b_eff: dict = None,
    team_a_games: list = None,
    team_b_games: list = None,
    team_a_injuries: list = None,
    team_b_injuries: list = None,
    seed_a: int = None,
    seed_b: int = None,
    weights: dict = None,
) -> dict:
    """
    Generate a full prediction for a head-to-head matchup.

    Parameters:
        team_a / team_b:          Basic team info dict (name, wins, losses)
        team_a_eff / team_b_eff:  Efficiency ratings dict (adj_o, adj_d, adj_em, etc.)
        team_a_games / team_b_games: Recent game results lists
        team_a_injuries / team_b_injuries: Injury news lists
        seed_a / seed_b:          Tournament seeds (optional)
        weights:                  Override default MODEL_WEIGHTS (optional)

    Returns a prediction dict with probabilities, reasons, and confidence.
    """
    w = weights or MODEL_WEIGHTS.copy()
    name_a = team_a.get("name", "Team A")
    name_b = team_b.get("name", "Team B")

    logger.info(f"Predicting: {name_a} vs {name_b}")

    # ── Step 1: Base strength from Efficiency Margin ──────
    base_score_a, base_score_b, eff_reason = _efficiency_component(
        team_a_eff, team_b_eff, name_a, name_b
    )
    eff_weight = w.get("adj_efficiency_margin", 0.35)

    # ── Step 2: Matchup edge (AdjO vs AdjD) ──────────────
    matchup = compute_matchup_edge(team_a_eff, team_b_eff)
    matchup_net = matchup.get("net_edge", 0.0)  # positive = Team A advantage
    matchup_weight = w.get("matchup_edge", 0.15)

    # ── Step 3: Recent form — last 5 games ────────────────
    trend_a = compute_trend_score(team_a_games or [])
    trend_b = compute_trend_score(team_b_games or [])
    form5_diff = trend_a["trend_score"] - trend_b["trend_score"]
    form5_weight = w.get("recent_form_5", 0.20)

    # ── Step 4: Recent form — last 10 games ───────────────
    form10_diff = (
        trend_a["last10_win_pct"] - trend_b["last10_win_pct"]
    )
    form10_weight = w.get("recent_form_10", 0.15)

    # ── Step 5: Injury penalty ────────────────────────────
    injury_adj_a, injury_reason_a = _injury_component(team_a_injuries or [], name_a)
    injury_adj_b, injury_reason_b = _injury_component(team_b_injuries or [], name_b)
    injury_diff   = injury_adj_a - injury_adj_b   # positive = Team A less affected
    injury_weight = w.get("injury_factor", 0.05)

    # ── Step 6: Opponent quality (seed as proxy) ──────────
    opp_diff = _seed_quality_component(seed_a, seed_b,
                                        team_a.get("wins", 0), team_a.get("losses", 0),
                                        team_b.get("wins", 0), team_b.get("losses", 0))
    opp_weight = w.get("opponent_quality", 0.10)

    # ── Combine all components ────────────────────────────
    # All diffs are on a scale of roughly -1.0 to +1.0
    # Positive = Team A advantage; Negative = Team B advantage
    composite_diff = (
        base_score_a    * eff_weight
        + matchup_net   * matchup_weight
        + form5_diff    * form5_weight
        + form10_diff   * form10_weight
        + injury_diff   * injury_weight
        + opp_diff      * opp_weight
    )

    # ── Convert to win probability ────────────────────────
    # Logistic (sigmoid) function: maps any real number to 0..1
    # Scale factor of 3 calibrates the curve width appropriately
    prob_a = _sigmoid(composite_diff * 3)
    prob_b = round(1.0 - prob_a, 4)
    prob_a = round(prob_a, 4)

    # ── Confidence tier ───────────────────────────────────
    max_prob    = max(prob_a, prob_b)
    confidence  = _get_confidence(max_prob)

    # ── Predicted winner ──────────────────────────────────
    if prob_a >= prob_b:
        predicted_winner = name_a
        winner_prob      = prob_a
        loser_prob       = prob_b
    else:
        predicted_winner = name_b
        winner_prob      = prob_b
        loser_prob       = prob_a

    # ── Upset detection ───────────────────────────────────
    is_upset, upset_reason = _detect_upset(
        prob_a, prob_b, seed_a, seed_b, name_a, name_b
    )

    # ── Score prediction ──────────────────────────────────
    score_a, score_b = _predict_score(
        prob_a, team_a_eff, team_b_eff, matchup.get("avg_tempo", 68)
    )

    # ── Top reasons (human-readable) ─────────────────────
    reasons = _build_reasons(
        name_a, name_b,
        base_score_a, eff_reason,
        matchup, trend_a, trend_b,
        injury_reason_a, injury_reason_b,
        seed_a, seed_b,
        prob_a, prob_b,
    )

    # ── Component breakdown (for transparency panel) ──────
    breakdown = {
        "efficiency_margin": {
            "weight": eff_weight,
            "score_a": round(base_score_a * eff_weight, 4),
            "description": eff_reason,
        },
        "matchup_edge": {
            "weight": matchup_weight,
            "score_a": round(matchup_net * matchup_weight, 4),
            "description": matchup.get("edge_summary", ""),
        },
        "recent_form_5": {
            "weight": form5_weight,
            "score_a": round(form5_diff * form5_weight, 4),
            "description": f"{name_a}: {trend_a['last5_wins']}-{trend_a['last5_losses']} L5 | "
                           f"{name_b}: {trend_b['last5_wins']}-{trend_b['last5_losses']} L5",
        },
        "recent_form_10": {
            "weight": form10_weight,
            "score_a": round(form10_diff * form10_weight, 4),
            "description": f"{name_a}: {trend_a['last10_wins']}-{trend_a['last10_losses']} L10 | "
                           f"{name_b}: {trend_b['last10_wins']}-{trend_b['last10_losses']} L10",
        },
        "injury_factor": {
            "weight": injury_weight,
            "score_a": round(injury_diff * injury_weight, 4),
            "description": f"{injury_reason_a} | {injury_reason_b}",
        },
        "opponent_quality": {
            "weight": opp_weight,
            "score_a": round(opp_diff * opp_weight, 4),
            "description": f"Seed/record quality adjustment",
        },
    }

    result = {
        "team_a":            name_a,
        "team_b":            name_b,
        "prob_a":            prob_a,
        "prob_b":            prob_b,
        "predicted_winner":  predicted_winner,
        "winner_prob":       winner_prob,
        "loser_prob":        loser_prob,
        "confidence":        confidence,
        "is_upset":          is_upset,
        "upset_reason":      upset_reason,
        "score_a":           score_a,
        "score_b":           score_b,
        "top_reasons":       reasons,
        "breakdown":         breakdown,
        "trend_a":           trend_a,
        "trend_b":           trend_b,
        "matchup":           matchup,
        "composite_diff":    round(composite_diff, 4),
        "generated_at":      datetime.utcnow().isoformat(),
        "data_warnings":     _build_warnings(team_a_eff, team_b_eff, team_a_games, team_b_games),
    }

    logger.info(f"Prediction: {name_a} {prob_a*100:.1f}% | {name_b} {prob_b*100:.1f}% | {confidence} confidence")
    return result


# ══════════════════════════════════════════════════════════════
#  COMPONENT FUNCTIONS
# ══════════════════════════════════════════════════════════════

def _efficiency_component(eff_a, eff_b, name_a, name_b):
    """
    Compute base strength difference from Adjusted Efficiency Margin.
    Returns (score_a_normalized, score_b_normalized, reason_text)
    score_a is positive when Team A is stronger.
    """
    if not eff_a or not eff_b:
        return 0.0, 0.0, "Efficiency data unavailable — using record-based fallback."

    em_a = eff_a.get("adj_em") or 0.0
    em_b = eff_b.get("adj_em") or 0.0
    diff = em_a - em_b

    # Normalize: a 20-point AdjEM gap is roughly a coin flip → large advantage
    normalized = diff / 20.0
    normalized = max(-1.0, min(1.0, normalized))

    if abs(diff) < 2:
        reason = f"Nearly identical efficiency margins ({em_a:.1f} vs {em_b:.1f}) — very even matchup."
    elif diff > 0:
        reason = (f"{name_a} has a superior net efficiency rating "
                  f"({em_a:+.1f} vs {em_b:+.1f}, gap of +{diff:.1f}).")
    else:
        reason = (f"{name_b} has a superior net efficiency rating "
                  f"({em_b:+.1f} vs {em_a:+.1f}, gap of +{abs(diff):.1f}).")

    return normalized, -normalized, reason


def _injury_component(injuries: list, team_name: str):
    """
    Estimate an injury penalty from -0.3 (major injuries) to 0.0 (no injuries).
    Returns (adjustment, description_text)
    """
    if not injuries:
        return 0.0, f"No injury concerns reported for {team_name}."

    out_count  = sum(1 for i in injuries if "out" in str(i.get("status", "")).lower())
    quest_count = sum(1 for i in injuries if "questionable" in str(i.get("status", "")).lower())

    penalty = min(0.3, out_count * 0.15 + quest_count * 0.05)

    if out_count > 0:
        desc = f"{team_name} missing {out_count} player(s) — notable availability concern."
    elif quest_count > 0:
        desc = f"{team_name} has {quest_count} questionable player(s)."
    else:
        desc = f"Minor injury notes for {team_name}."

    return -penalty, desc


def _seed_quality_component(sa, sb, wa, la, wb, lb) -> float:
    """
    Minor adjustment based on tournament seed and win %.
    Returns a value from -0.3 to +0.3 (Team A relative advantage).
    """
    # Win percentage signal
    total_a = wa + la
    total_b = wb + lb
    wp_a = wa / total_a if total_a > 0 else 0.5
    wp_b = wb / total_b if total_b > 0 else 0.5
    wp_diff = wp_a - wp_b  # -1..+1

    # Seed signal (lower seed number = better team)
    seed_diff = 0.0
    if sa and sb:
        # Normalize seed difference to -1..+1 range
        seed_diff = (sb - sa) / 15.0  # positive when A is better seed

    return round(wp_diff * 0.5 + seed_diff * 0.5, 3)


def _predict_score(prob_a: float, eff_a: dict, eff_b: dict, avg_tempo: float):
    """
    Generate approximate predicted scores.
    Not a rigorous model — gives a reasonable ballpark.
    """
    # Base score from tempo (more possessions = more points)
    base = 55 + (avg_tempo - 65) * 0.8
    spread = abs(prob_a - 0.5) * 30  # bigger probability gap = bigger score margin

    if prob_a >= 0.5:
        score_a = round(base + spread / 2)
        score_b = round(base - spread / 2)
    else:
        score_a = round(base - spread / 2)
        score_b = round(base + spread / 2)

    score_a = max(score_a, score_b + 1)
    return score_a, score_b


def _detect_upset(prob_a, prob_b, seed_a, seed_b, name_a, name_b):
    """
    Flag if the predicted result is an upset (higher seed wins).
    """
    if not seed_a or not seed_b:
        is_upset = (1 - max(prob_a, prob_b)) > UPSET_THRESHOLD
        reason   = "No seed data — flagging as potential upset due to tight probabilities." if is_upset else ""
        return is_upset, reason

    # Team with lower seed number is the "favorite"
    if seed_a < seed_b:
        # Team A is the favorite; upset if Team B wins
        is_upset = prob_b > UPSET_THRESHOLD
    else:
        # Team B is the favorite; upset if Team A wins
        is_upset = prob_a > UPSET_THRESHOLD

    if is_upset:
        reason = (f"⚠️ Upset Alert: A #{max(seed_a, seed_b)} seed has a "
                  f"{max(prob_a, prob_b)*100:.0f}% chance here. "
                  f"Historical upset risk is real in this range.")
    else:
        reason = ""

    return is_upset, reason


def _get_confidence(max_prob: float) -> str:
    """Map a win probability to a confidence tier label."""
    if max_prob >= CONFIDENCE_HIGH:
        return "High"
    elif max_prob >= CONFIDENCE_MEDIUM:
        return "Medium"
    else:
        return "Low"


def _sigmoid(x: float) -> float:
    """Standard logistic function — maps any number to 0..1."""
    return 1.0 / (1.0 + math.exp(-x))


def _build_reasons(name_a, name_b, eff_score, eff_reason, matchup,
                   trend_a, trend_b, inj_a, inj_b, seed_a, seed_b,
                   prob_a, prob_b) -> list:
    """Build a prioritized list of top reasons driving the prediction."""
    reasons = []

    # Reason 1: Efficiency edge
    reasons.append(eff_reason)

    # Reason 2: Matchup edge
    if matchup.get("edge_summary"):
        reasons.append(matchup["edge_summary"])

    # Reason 3: Trend direction
    if trend_a.get("trend_direction") != "stable":
        reasons.append(f"{name_a} is {trend_a['trend_direction']}: {trend_a.get('summary', '')}")
    if trend_b.get("trend_direction") != "stable":
        reasons.append(f"{name_b} is {trend_b.get('trend_direction', 'stable')}: {trend_b.get('summary', '')}")

    # Reason 4: Neutral court record
    nw_a = trend_a.get("neutral_wins", 0)
    nl_a = trend_a.get("neutral_losses", 0)
    nw_b = trend_b.get("neutral_wins", 0)
    nl_b = trend_b.get("neutral_losses", 0)
    if nw_a + nl_a >= 2 or nw_b + nl_b >= 2:
        reasons.append(
            f"Neutral court records — {name_a}: {nw_a}-{nl_a}, {name_b}: {nw_b}-{nl_b}. "
            f"March Madness is always on neutral courts."
        )

    # Reason 5: Injuries
    if "concern" in inj_a.lower() or "missing" in inj_a.lower():
        reasons.append(inj_a)
    if "concern" in inj_b.lower() or "missing" in inj_b.lower():
        reasons.append(inj_b)

    # Reason 6: Seed context
    if seed_a and seed_b:
        reasons.append(
            f"Tournament seeds: #{seed_a} {name_a} vs #{seed_b} {name_b}. "
            f"Historically, lower seeds win ~{_historical_seed_win_pct(seed_a, seed_b)*100:.0f}% of the time."
        )

    return reasons[:5]  # Return top 5 reasons only


def _historical_seed_win_pct(seed_a, seed_b) -> float:
    """
    Rough historical win rate for the lower-numbered seed.
    Based on NCAA tournament historical data (1985-present).
    """
    matchup = tuple(sorted([seed_a, seed_b]))
    historical = {
        (1, 16): 0.993, (2, 15): 0.940, (3, 14): 0.850,
        (4, 13): 0.793, (5, 12): 0.647, (6, 11): 0.627,
        (7, 10): 0.607, (8, 9):  0.513,
    }
    better_seed = min(seed_a, seed_b)
    worse_seed  = max(seed_a, seed_b)
    rate = historical.get((better_seed, worse_seed), 0.55)
    # Return win rate for seed_a's perspective
    return rate if seed_a < seed_b else (1 - rate)


def _build_warnings(eff_a, eff_b, games_a, games_b) -> list:
    """Build a list of data quality warnings to show in the UI."""
    warnings = []
    if not eff_a:
        warnings.append("⚠️ Missing efficiency data for Team A — prediction reliability reduced.")
    if not eff_b:
        warnings.append("⚠️ Missing efficiency data for Team B — prediction reliability reduced.")
    if not games_a or len(games_a) < 5:
        warnings.append("⚠️ Fewer than 5 recent games available for Team A.")
    if not games_b or len(games_b) < 5:
        warnings.append("⚠️ Fewer than 5 recent games available for Team B.")
    return warnings
