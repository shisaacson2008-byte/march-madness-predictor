"""
data_sources/barttorvik.py
─────────────────────────────────────────────────────────────
Barttorvik / T-Rank Fetcher

Barttorvik.com is a free college basketball analytics site
that provides KenPom-style efficiency metrics for every
Division I team. We use it as the primary source for:

  - Adjusted Offensive Efficiency (AdjO)
  - Adjusted Defensive Efficiency (AdjD)
  - Adjusted Efficiency Margin / Net Rating (AdjEM)
  - Adjusted Tempo
  - Strength of Schedule

No login or API key required — it's publicly accessible.
If Barttorvik is down, the app falls back to whatever is
cached in the database.
─────────────────────────────────────────────────────────────
"""

import requests
import json
from datetime import datetime
from typing import Optional

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import REQUEST_TIMEOUT
from database.db import get_connection, record_freshness
from utils.logger import get_logger

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; MarchMadnessPredictorEducational/1.0)",
    "Referer": "https://barttorvik.com/",
}

# Barttorvik T-Rank JSON endpoint
# The ?json=1 flag returns machine-readable data
TRANK_URL = "https://barttorvik.com/trank.php?json=1"


def fetch_efficiency_ratings(year: int = 2025) -> list:
    """
    Fetch all teams' efficiency ratings from Barttorvik.

    Returns a list of dicts, one per team, with keys:
        team_name, adj_o, adj_d, adj_em, adj_t, luck, sos, pyth_exp
    """
    url = f"https://barttorvik.com/trank.php?year={year}&json=1"
    logger.info(f"Fetching Barttorvik T-Rank ratings (year={year})...")

    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        raw = resp.json()
    except requests.Timeout:
        logger.warning("Barttorvik request timed out.")
        return []
    except requests.HTTPError as e:
        logger.warning(f"Barttorvik HTTP error: {e}")
        return []
    except Exception as e:
        logger.error(f"Barttorvik fetch failed: {e}")
        return []

    # Barttorvik returns a list of team arrays.
    # The column order is documented at barttorvik.com
    # We parse it carefully with fallback for missing fields.
    ratings = []
    for entry in raw:
        try:
            # Barttorvik column layout (0-indexed):
            # 0: team name, 1: conf, 2: record, 3: adj_o, 4: adj_d,
            # 5: adj_t, 6: luck, 7-11: opponent metrics, 12: adj_em rank
            team_name = str(entry[0]).strip()
            conf      = str(entry[1]).strip() if len(entry) > 1 else ""
            adj_o     = _safe_float(entry[3])   if len(entry) > 3  else None
            adj_d     = _safe_float(entry[4])   if len(entry) > 4  else None
            adj_t     = _safe_float(entry[5])   if len(entry) > 5  else None
            luck      = _safe_float(entry[6])   if len(entry) > 6  else None

            # Adjusted Efficiency Margin = AdjO - AdjD
            adj_em = None
            if adj_o is not None and adj_d is not None:
                adj_em = round(adj_o - adj_d, 2)

            # Pythagorean expected win % (simple approximation using adj_em)
            pyth_exp = None
            if adj_em is not None:
                # Logistic-style conversion: higher adj_em → higher expected win %
                import math
                pyth_exp = round(1 / (1 + math.exp(-adj_em / 10)), 4)

            # Strength of Schedule (approximate from opponent adj_em if available)
            sos = _safe_float(entry[10]) if len(entry) > 10 else None

            ratings.append({
                "team_name":  team_name,
                "conference": conf,
                "adj_o":      adj_o,
                "adj_d":      adj_d,
                "adj_em":     adj_em,
                "adj_t":      adj_t,
                "luck":       luck,
                "pyth_exp":   pyth_exp,
                "sos":        sos,
                "source":     "barttorvik",
                "fetched_at": datetime.utcnow().isoformat(),
            })
        except (IndexError, TypeError) as e:
            logger.debug(f"Skipping malformed Barttorvik entry: {e}")
            continue

    logger.info(f"Parsed {len(ratings)} team efficiency ratings from Barttorvik.")
    return ratings


def save_ratings_to_db(ratings: list):
    """
    Save Barttorvik efficiency ratings to our SQLite cache.
    We use team name as the key since Barttorvik doesn't use ESPN IDs.
    """
    if not ratings:
        logger.warning("No ratings to save.")
        return

    conn = get_connection()

    # Clear old Barttorvik entries before re-inserting
    conn.execute("DELETE FROM efficiency_ratings WHERE source = 'barttorvik'")

    conn.executemany("""
        INSERT INTO efficiency_ratings
            (team_id, team_name, adj_o, adj_d, adj_em, adj_t, luck, pyth_exp, sos, source, fetched_at)
        VALUES
            (:team_name, :team_name, :adj_o, :adj_d, :adj_em, :adj_t, :luck, :pyth_exp, :sos, :source, :fetched_at)
    """, ratings)

    conn.commit()
    conn.close()

    record_freshness("barttorvik", len(ratings))
    logger.info(f"Saved {len(ratings)} Barttorvik ratings to database.")


def load_ratings_from_db() -> dict:
    """
    Load all efficiency ratings from the database.
    Returns a dict keyed by team name (lowercase) for easy lookup.
    """
    conn = get_connection()
    rows = conn.execute("SELECT * FROM efficiency_ratings").fetchall()
    conn.close()

    result = {}
    for row in rows:
        d    = dict(row)
        key  = d["team_name"].lower().strip()
        result[key] = d

    logger.info(f"Loaded {len(result)} efficiency ratings from DB cache.")
    return result


def get_team_efficiency(team_name: str, ratings_cache: dict = None) -> Optional[dict]:
    """
    Look up a single team's efficiency stats.

    First tries an exact name match (case-insensitive).
    Falls back to partial match if exact fails.
    Returns None if no match found.
    """
    if ratings_cache is None:
        ratings_cache = load_ratings_from_db()

    key = team_name.lower().strip()

    # Try exact match first
    if key in ratings_cache:
        return ratings_cache[key]

    # Try partial match (e.g. "UConn" matches "Connecticut")
    for cached_key, data in ratings_cache.items():
        if key in cached_key or cached_key in key:
            logger.debug(f"Partial name match: '{team_name}' → '{data['team_name']}'")
            return data

    logger.warning(f"No efficiency rating found for team: '{team_name}'")
    return None


# ── Utility ────────────────────────────────────────────────

def _safe_float(value) -> Optional[float]:
    """Convert a value to float, return None if it fails."""
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
