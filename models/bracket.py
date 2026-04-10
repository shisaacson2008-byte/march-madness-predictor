"""
models/bracket.py
─────────────────────────────────────────────────────────────
Bracket Simulator

This module simulates the entire March Madness bracket
using our prediction model. It runs each matchup through
the predictor and advances the winner until we have a
champion.

You can use it for:
  - Generating a full bracket prediction
  - Running multiple simulations to find the most likely outcomes
  - Tracking your paper bracket picks
─────────────────────────────────────────────────────────────
"""

from typing import Optional
from models.predictor import predict_matchup
from utils.logger import get_logger

logger = get_logger(__name__)


# ── Standard 2025 Tournament Teams ────────────────────────
# Format: { "Region": [(team_name, seed), ...] }
# Teams are listed in standard bracket order (seeds 1-16)
# Update this with the actual 2025 bracket when it's announced!
DEFAULT_2025_BRACKET = {
    "East": [
        ("Duke",             1), ("American",        16),
        ("Mississippi St",   8), ("Baylor",           9),
        ("Michigan St",      5), ("Bryant",          12),
        ("Missouri",         4), ("Drake",           13),
        ("Memphis",          6), ("Colorado St",     11),
        ("Maryland",         3), ("Grand Canyon",    14),
        ("Purdue",           7), ("High Point",      10),
        ("Tennessee",        2), ("Wofford",         15),
    ],
    "West": [
        ("Florida",          1), ("Norfolk St",      16),
        ("UConn",            8), ("Oklahoma",         9),
        ("Clemson",          5), ("McNeese",         12),
        ("Purdue",           4), ("Montana",         13),
        ("BYU",              6), ("VCU",             11),
        ("Wisconsin",        3), ("Lipscomb",        14),
        ("Saint Mary's",     7), ("Vanderbilt",      10),
        ("Alabama",          2), ("Robert Morris",   15),
    ],
    "South": [
        ("Auburn",           1), ("Alabama St",      16),
        ("Louisville",       8), ("Creighton",        9),
        ("Michigan",         5), ("UC Irvine",       12),
        ("Texas A&M",        4), ("Yale",            13),
        ("Ole Miss",         6), ("New Mexico",      11),
        ("Iowa State",       3), ("Lipscomb",        14),
        ("Gonzaga",          7), ("Georgia",         10),
        ("Michigan St",      2), ("Bryant",          15),
    ],
    "Midwest": [
        ("Houston",          1), ("SIU Edwardsville",16),
        ("Illinois",         8), ("Xavier",           9),
        ("Clemson",          5), ("McNeese",         12),
        ("Kansas",           4), ("High Point",      13),
        ("Marquette",        6), ("New Mexico",      11),
        ("Kentucky",         3), ("Troy",            14),
        ("UCLA",             7), ("Utah State",      10),
        ("Tennessee",        2), ("Wofford",         15),
    ],
}

ROUND_NAMES = [
    "First Round (64)",
    "Second Round (32)",
    "Sweet Sixteen",
    "Elite Eight",
    "Final Four",
    "Championship",
]


def simulate_bracket(
    bracket: dict = None,
    efficiency_ratings: dict = None,
    weights: dict = None,
) -> dict:
    """
    Simulate the full NCAA tournament bracket.

    bracket:            Dict of {region: [(team_name, seed), ...]}
                        Defaults to DEFAULT_2025_BRACKET
    efficiency_ratings: Dict of team_name → efficiency data
                        (from Barttorvik or KenPom adapter)
    weights:            Model weight overrides

    Returns a result dict with:
        - region_results: round-by-round results per region
        - final_four:     4 teams advancing to Final Four
        - championship:   2 teams in the final
        - champion:       predicted champion
        - all_games:      flat list of every predicted game
    """
    bracket = bracket or DEFAULT_2025_BRACKET
    eff     = efficiency_ratings or {}
    all_games = []

    # ── Simulate each region (First Round → Elite Eight) ──
    region_winners = {}  # Maps region name → (team_name, seed)
    region_results = {}

    for region, teams in bracket.items():
        logger.info(f"Simulating {region} region...")
        region_round_results = []
        current_field = teams[:]  # copy the list

        round_idx = 0
        while len(current_field) > 1:
            round_name   = ROUND_NAMES[round_idx] if round_idx < len(ROUND_NAMES) else f"Round {round_idx+1}"
            round_games  = []
            next_round   = []

            for i in range(0, len(current_field), 2):
                if i + 1 >= len(current_field):
                    # Bye — shouldn't happen in a proper bracket
                    next_round.append(current_field[i])
                    continue

                name_a, seed_a = current_field[i]
                name_b, seed_b = current_field[i + 1]

                # Build minimal team dicts for the predictor
                team_a_info = _minimal_team(name_a, seed_a, eff)
                team_b_info = _minimal_team(name_b, seed_b, eff)
                eff_a = eff.get(name_a.lower().strip())
                eff_b = eff.get(name_b.lower().strip())

                pred = predict_matchup(
                    team_a       = team_a_info,
                    team_b       = team_b_info,
                    team_a_eff   = eff_a,
                    team_b_eff   = eff_b,
                    seed_a       = seed_a,
                    seed_b       = seed_b,
                    weights      = weights,
                )

                # Determine winner
                winner_name = pred["predicted_winner"]
                winner_seed = seed_a if winner_name == name_a else seed_b

                game_summary = {
                    "region":    region,
                    "round":     round_name,
                    "team_a":    name_a,
                    "seed_a":    seed_a,
                    "team_b":    name_b,
                    "seed_b":    seed_b,
                    "winner":    winner_name,
                    "winner_seed": winner_seed,
                    "prob_a":    pred["prob_a"],
                    "prob_b":    pred["prob_b"],
                    "score_a":   pred.get("score_a"),
                    "score_b":   pred.get("score_b"),
                    "is_upset":  pred.get("is_upset", False),
                    "confidence": pred.get("confidence"),
                }

                round_games.append(game_summary)
                all_games.append(game_summary)
                next_round.append((winner_name, winner_seed))

            region_round_results.append({
                "round":  round_name,
                "games":  round_games,
            })
            current_field = next_round
            round_idx    += 1

        # The last team standing from this region advances to Final Four
        region_winner = current_field[0] if current_field else ("Unknown", 0)
        region_winners[region] = region_winner
        region_results[region] = region_round_results
        logger.info(f"{region} winner: {region_winner[0]} (#{region_winner[1]} seed)")

    # ── Final Four ─────────────────────────────────────────
    # Standard bracket pairing: East vs West, South vs Midwest
    final_four_pairs = [
        ("East", "West"),
        ("South", "Midwest"),
    ]
    championship_teams = []
    ff_games = []

    for region_a_name, region_b_name in final_four_pairs:
        team_a_tuple = region_winners.get(region_a_name, ("TBD", 0))
        team_b_tuple = region_winners.get(region_b_name, ("TBD", 0))
        name_a, seed_a = team_a_tuple
        name_b, seed_b = team_b_tuple

        eff_a = eff.get(name_a.lower().strip())
        eff_b = eff.get(name_b.lower().strip())

        pred = predict_matchup(
            team_a     = _minimal_team(name_a, seed_a, eff),
            team_b     = _minimal_team(name_b, seed_b, eff),
            team_a_eff = eff_a,
            team_b_eff = eff_b,
            seed_a     = seed_a,
            seed_b     = seed_b,
            weights    = weights,
        )

        winner_name = pred["predicted_winner"]
        winner_seed = seed_a if winner_name == name_a else seed_b
        championship_teams.append((winner_name, winner_seed))

        game = {
            "region":    "Final Four",
            "round":     "Final Four",
            "team_a":    name_a, "seed_a": seed_a,
            "team_b":    name_b, "seed_b": seed_b,
            "winner":    winner_name, "winner_seed": winner_seed,
            "prob_a":    pred["prob_a"], "prob_b": pred["prob_b"],
            "score_a":   pred.get("score_a"), "score_b": pred.get("score_b"),
            "is_upset":  pred.get("is_upset", False),
            "confidence": pred.get("confidence"),
        }
        ff_games.append(game)
        all_games.append(game)

    # ── Championship ───────────────────────────────────────
    champion = ("TBD", 0)
    championship_game = None

    if len(championship_teams) == 2:
        (name_a, seed_a), (name_b, seed_b) = championship_teams
        eff_a = eff.get(name_a.lower().strip())
        eff_b = eff.get(name_b.lower().strip())

        pred = predict_matchup(
            team_a     = _minimal_team(name_a, seed_a, eff),
            team_b     = _minimal_team(name_b, seed_b, eff),
            team_a_eff = eff_a,
            team_b_eff = eff_b,
            seed_a     = seed_a,
            seed_b     = seed_b,
            weights    = weights,
        )

        champion_name = pred["predicted_winner"]
        champion_seed = seed_a if champion_name == name_a else seed_b
        champion = (champion_name, champion_seed)

        championship_game = {
            "region": "Championship",
            "round":  "Championship",
            "team_a": name_a, "seed_a": seed_a,
            "team_b": name_b, "seed_b": seed_b,
            "winner": champion_name, "winner_seed": champion_seed,
            "prob_a": pred["prob_a"], "prob_b": pred["prob_b"],
            "score_a": pred.get("score_a"), "score_b": pred.get("score_b"),
            "is_upset": pred.get("is_upset", False),
            "confidence": pred.get("confidence"),
        }
        all_games.append(championship_game)
        logger.info(f"🏆 Predicted Champion: {champion_name} (#{champion_seed} seed)")

    return {
        "region_results":    region_results,
        "region_winners":    {r: {"name": t[0], "seed": t[1]} for r, t in region_winners.items()},
        "final_four":        [{"name": t[0], "seed": t[1]} for t in region_winners.values()],
        "final_four_games":  ff_games,
        "championship_teams": [{"name": t[0], "seed": t[1]} for t in championship_teams],
        "championship_game": championship_game,
        "champion":          {"name": champion[0], "seed": champion[1]},
        "all_games":         all_games,
        "total_upsets":      sum(1 for g in all_games if g.get("is_upset")),
    }


# ── Helpers ────────────────────────────────────────────────

def _minimal_team(name: str, seed: int, eff_cache: dict) -> dict:
    """
    Build a minimal team dict for the predictor.
    Uses seed to estimate wins/losses when live data isn't available.
    """
    # Better seeds generally have better records
    est_wins   = max(18, 32 - seed * 1)
    est_losses = max(2,  seed)
    return {
        "name":    name,
        "wins":    est_wins,
        "losses":  est_losses,
        "win_pct": est_wins / (est_wins + est_losses),
    }
