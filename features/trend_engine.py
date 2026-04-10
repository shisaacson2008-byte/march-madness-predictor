"""
features/trend_engine.py
─────────────────────────────────────────────────────────────
Trend Engine

This module looks at a team's recent game history and
produces a "trend score" that tells us whether the team
is getting better, staying stable, or declining.

We analyze:
  - Last 5 games win/loss record
  - Last 10 games win/loss record
  - Rolling point differential (are they winning by more or less?)
  - Improvement or decline over time
  - Performance on neutral courts (important for March Madness!)

The trend score is then used as one of the inputs to the
final win probability model.
─────────────────────────────────────────────────────────────
"""

from typing import Optional
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from utils.logger import get_logger

logger = get_logger(__name__)


def compute_trend_score(games: list) -> dict:
    """
    Analyze a team's recent game results and produce a trend summary.

    games: list of game dicts (from ESPN fetcher), most recent first.
           Each dict has: result ("W"/"L"), point_diff, location, opponent

    Returns a dict with:
        - last5_wins, last5_losses
        - last10_wins, last10_losses
        - last5_win_pct
        - last10_win_pct
        - avg_margin_last5  (average point differential)
        - avg_margin_last10
        - neutral_wins, neutral_losses
        - trend_direction: "improving", "stable", or "declining"
        - trend_score: a float from -1.0 to +1.0
        - summary: plain English description
    """
    if not games:
        return _empty_trend()

    last5  = games[:5]
    last10 = games[:10]

    # ── Win/Loss records ──────────────────────────────────
    last5_wins   = sum(1 for g in last5  if g.get("result") == "W")
    last5_losses = len(last5) - last5_wins
    last10_wins  = sum(1 for g in last10 if g.get("result") == "W")
    last10_losses = len(last10) - last10_wins

    last5_win_pct  = last5_wins  / len(last5)  if last5  else 0.5
    last10_win_pct = last10_wins / len(last10) if last10 else 0.5

    # ── Point differentials ───────────────────────────────
    margins5  = [g.get("point_diff", 0) for g in last5  if g.get("point_diff") is not None]
    margins10 = [g.get("point_diff", 0) for g in last10 if g.get("point_diff") is not None]

    avg_margin5  = sum(margins5)  / len(margins5)  if margins5  else 0.0
    avg_margin10 = sum(margins10) / len(margins10) if margins10 else 0.0

    # ── Neutral court performance ─────────────────────────
    neutral_games = [g for g in games if g.get("location") == "neutral"]
    neutral_wins   = sum(1 for g in neutral_games if g.get("result") == "W")
    neutral_losses = len(neutral_games) - neutral_wins

    # ── Trend direction ───────────────────────────────────
    # Compare last5 win% vs last10 win% — if recent is better, improving
    if len(last5) >= 3 and len(last10) >= 6:
        if last5_win_pct > last10_win_pct + 0.15:
            trend_direction = "improving"
        elif last5_win_pct < last10_win_pct - 0.15:
            trend_direction = "declining"
        else:
            trend_direction = "stable"
    else:
        trend_direction = "stable"  # Not enough data to judge

    # ── Trend score: -1.0 (bad) to +1.0 (great) ─────────
    # Weighted average of recent win pct and margin
    win_component    = (last5_win_pct * 0.6 + last10_win_pct * 0.4) * 2 - 1  # scale to -1..+1
    margin_component = _normalize_margin(avg_margin5)
    trend_score      = round(win_component * 0.7 + margin_component * 0.3, 3)
    trend_score      = max(-1.0, min(1.0, trend_score))  # clamp

    # ── Plain English summary ─────────────────────────────
    summary = _build_summary(
        last5_wins, last5_losses, last10_wins, last10_losses,
        avg_margin5, trend_direction, neutral_wins, neutral_losses
    )

    return {
        "last5_wins":        last5_wins,
        "last5_losses":      last5_losses,
        "last5_win_pct":     round(last5_win_pct, 3),
        "last10_wins":       last10_wins,
        "last10_losses":     last10_losses,
        "last10_win_pct":    round(last10_win_pct, 3),
        "avg_margin_last5":  round(avg_margin5, 1),
        "avg_margin_last10": round(avg_margin10, 1),
        "neutral_wins":      neutral_wins,
        "neutral_losses":    neutral_losses,
        "trend_direction":   trend_direction,
        "trend_score":       trend_score,
        "summary":           summary,
        "games_analyzed":    len(games),
    }


def compute_matchup_edge(team_a_eff: dict, team_b_eff: dict) -> dict:
    """
    Detect specific matchup advantages between two teams
    using KenPom-style efficiency metrics.

    team_a_eff / team_b_eff: efficiency dicts with adj_o, adj_d, adj_t

    Returns a dict describing the matchup edges:
        - offense_vs_defense_a: how Team A's offense matches vs Team B's defense
        - offense_vs_defense_b: how Team B's offense matches vs Team A's defense
        - tempo_clash: "fast", "slow", or "neutral" pace battle
        - net_edge: positive = Team A edge, negative = Team B edge
        - edge_summary: plain English description
    """
    if not team_a_eff or not team_b_eff:
        return {"net_edge": 0.0, "edge_summary": "Insufficient efficiency data for matchup analysis."}

    adj_o_a = team_a_eff.get("adj_o") or 0
    adj_d_a = team_a_eff.get("adj_d") or 0
    adj_o_b = team_b_eff.get("adj_o") or 0
    adj_d_b = team_b_eff.get("adj_d") or 0
    adj_t_a = team_a_eff.get("adj_t") or 68
    adj_t_b = team_b_eff.get("adj_t") or 68

    # AdjO vs opponent AdjD  — higher is better for the offense
    # Typical values: AdjO ~100-120, AdjD ~90-115
    off_edge_a = adj_o_a - adj_d_b   # positive = Team A offense > Team B defense
    off_edge_b = adj_o_b - adj_d_a   # positive = Team B offense > Team A defense

    # Tempo clash: who controls pace?
    avg_tempo = (adj_t_a + adj_t_b) / 2
    if avg_tempo >= 70:
        tempo_style = "fast"
        tempo_note  = "This game projects as a high-tempo, high-scoring affair."
    elif avg_tempo <= 64:
        tempo_style = "slow"
        tempo_note  = "This game projects as a slow, grind-it-out defensive battle."
    else:
        tempo_style = "neutral"
        tempo_note  = "Tempo projects as moderate — no significant pace clash."

    # Net edge: positive → Team A wins the efficiency matchup
    net_edge = round((off_edge_a - off_edge_b) / 20, 3)  # normalize to ~-1..+1
    net_edge = max(-1.0, min(1.0, net_edge))

    # Build explanation
    edges = []
    if off_edge_a > 5:
        edges.append(f"Team A's offense significantly outpaces Team B's defense (+{off_edge_a:.1f})")
    elif off_edge_a > 2:
        edges.append(f"Team A has a slight offensive edge (+{off_edge_a:.1f})")

    if off_edge_b > 5:
        edges.append(f"Team B's offense significantly outpaces Team A's defense (+{off_edge_b:.1f})")
    elif off_edge_b > 2:
        edges.append(f"Team B has a slight offensive edge (+{off_edge_b:.1f})")

    if not edges:
        edges.append("Offenses and defenses are closely matched.")

    edges.append(tempo_note)

    return {
        "offense_vs_defense_a": round(off_edge_a, 2),
        "offense_vs_defense_b": round(off_edge_b, 2),
        "tempo_style":          tempo_style,
        "avg_tempo":            round(avg_tempo, 1),
        "net_edge":             net_edge,
        "edge_summary":         " ".join(edges),
    }


# ── Helpers ────────────────────────────────────────────────

def _normalize_margin(margin: float) -> float:
    """
    Convert a point differential into a -1 to +1 score.
    A +15 margin is considered excellent; -15 is very poor.
    """
    return max(-1.0, min(1.0, margin / 15))


def _build_summary(l5w, l5l, l10w, l10l, avg_margin, direction, nw, nl) -> str:
    """Build a 2-sentence plain English trend summary."""
    record5  = f"{l5w}-{l5l} in their last {l5w+l5l} games"
    record10 = f"{l10w}-{l10l} in their last {l10w+l10l} games"

    if direction == "improving":
        dir_text = "trending upward heading into the tournament"
    elif direction == "declining":
        dir_text = "showing some concerning signs of decline recently"
    else:
        dir_text = "playing consistently at their season-long level"

    margin_text = ""
    if avg_margin > 10:
        margin_text = f" They're winning by an average of {avg_margin:.1f} points recently."
    elif avg_margin < -5:
        margin_text = f" They've been on the wrong end of close games, averaging {avg_margin:.1f} pts."

    neutral_text = ""
    if nw + nl >= 3:
        neutral_text = f" On neutral courts: {nw}-{nl}."

    return (
        f"This team is {record5} and {record10}, {dir_text}."
        f"{margin_text}{neutral_text}"
    )


def _empty_trend() -> dict:
    """Return a blank trend dict when no game data is available."""
    return {
        "last5_wins": 0, "last5_losses": 0, "last5_win_pct": 0.5,
        "last10_wins": 0, "last10_losses": 0, "last10_win_pct": 0.5,
        "avg_margin_last5": 0.0, "avg_margin_last10": 0.0,
        "neutral_wins": 0, "neutral_losses": 0,
        "trend_direction": "unknown", "trend_score": 0.0,
        "summary": "No recent game data available.",
        "games_analyzed": 0,
    }
