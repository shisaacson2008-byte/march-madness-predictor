"""
data_sources/espn.py
─────────────────────────────────────────────────────────────
ESPN Data Fetcher

ESPN has a free, unofficial public API that requires no
login or API key. We use it to get:
  - Team records (wins, losses)
  - Recent game scores
  - Rankings (AP Top 25)
  - Injury / availability news
  - Live scoreboard / upcoming games

If ESPN is down or returns bad data, we log the error and
return empty results instead of crashing the app.
─────────────────────────────────────────────────────────────
"""

import requests
import sqlite3
from datetime import datetime
from typing import Optional

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import ESPN_BASE, ESPN_SCOREBOARD, ESPN_TEAMS, ESPN_RANKINGS, REQUEST_TIMEOUT
from database.db import get_connection, record_freshness
from utils.logger import get_logger

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; MarchMadnessPredictorEducational/1.0)"
}


# ── Helper: safe HTTP GET ──────────────────────────────────

def _fetch(url: str, params: dict = None) -> Optional[dict]:
    """
    Make a GET request and return parsed JSON.
    Returns None if anything goes wrong — never crashes.
    """
    try:
        resp = requests.get(url, headers=HEADERS, params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.Timeout:
        logger.warning(f"Timeout fetching: {url}")
    except requests.HTTPError as e:
        logger.warning(f"HTTP error {e.response.status_code} fetching: {url}")
    except Exception as e:
        logger.error(f"Unexpected error fetching {url}: {e}")
    return None


# ── Rankings ───────────────────────────────────────────────

def fetch_rankings() -> dict:
    """
    Pull the AP Top 25 poll.
    Returns a dict mapping team_id → rank number (1–25).
    """
    logger.info("Fetching AP rankings from ESPN...")
    data = _fetch(ESPN_RANKINGS)
    if not data:
        return {}

    ranked = {}
    for poll in data.get("rankings", []):
        # We want the AP Men's Basketball poll specifically
        if "AP" in poll.get("name", ""):
            for entry in poll.get("ranks", []):
                tid  = str(entry.get("team", {}).get("id", ""))
                rank = entry.get("current", 99)
                if tid:
                    ranked[tid] = rank

    logger.info(f"Found {len(ranked)} ranked teams.")
    return ranked


# ── Team Records ───────────────────────────────────────────

def fetch_team_record(team_id: str) -> Optional[dict]:
    """
    Fetch a single team's basic info: name, record, conference.
    """
    data = _fetch(f"{ESPN_TEAMS}/{team_id}")
    if not data:
        return None

    team     = data.get("team", {})
    records  = team.get("record", {}).get("items", [])
    wins = losses = 0
    for item in records:
        if item.get("type") == "total":
            stats  = {s["name"]: s["value"] for s in item.get("stats", [])}
            wins   = int(stats.get("wins",   0))
            losses = int(stats.get("losses", 0))
            break

    return {
        "team_id":    str(team.get("id", team_id)),
        "name":       team.get("displayName", "Unknown"),
        "abbrev":     team.get("abbreviation", "???"),
        "conference": (team.get("groups") or [{}])[0].get("name", ""),
        "wins":       wins,
        "losses":     losses,
        "logo_url":   (team.get("logos") or [{}])[0].get("href", ""),
        "fetched_at": datetime.utcnow().isoformat(),
    }


# ── Scoreboard / Recent Games ──────────────────────────────

def fetch_scoreboard(date_str: str = None) -> list:
    """
    Fetch today's games (or a specific date's games).
    date_str format: "YYYYMMDD"

    Returns a list of game dicts with both teams' info.
    """
    params = {"groups": 100, "limit": 200}
    if date_str:
        params["dates"] = date_str

    logger.info(f"Fetching scoreboard (date={date_str or 'today'})...")
    data = _fetch(ESPN_SCOREBOARD, params)
    if not data:
        return []

    games = []
    for event in data.get("events", []):
        comps = (event.get("competitions") or [{}])[0]
        competitors = comps.get("competitors", [])
        if len(competitors) < 2:
            continue

        # ESPN always puts home team first
        home = competitors[0]
        away = competitors[1]

        game = {
            "game_id":    event.get("id"),
            "name":       event.get("shortName", ""),
            "date":       event.get("date", ""),
            "status":     event.get("status", {}).get("type", {}).get("description", ""),
            "is_neutral": comps.get("neutralSite", False),
            "home": {
                "team_id": str(home.get("team", {}).get("id", "")),
                "name":    home.get("team", {}).get("displayName", ""),
                "score":   home.get("score", ""),
                "winner":  home.get("winner", False),
                "record":  home.get("records", [{}])[0].get("summary", ""),
            },
            "away": {
                "team_id": str(away.get("team", {}).get("id", "")),
                "name":    away.get("team", {}).get("displayName", ""),
                "score":   away.get("score", ""),
                "winner":  away.get("winner", False),
                "record":  away.get("records", [{}])[0].get("summary", ""),
            },
        }
        games.append(game)

    logger.info(f"Found {len(games)} games on scoreboard.")
    return games


def fetch_recent_games(team_id: str, limit: int = 10) -> list:
    """
    Pull the last N games for a specific team.
    We use the team schedule endpoint to get this.
    Returns a list of simplified game result dicts.
    """
    url  = f"{ESPN_TEAMS}/{team_id}/schedule"
    data = _fetch(url)
    if not data:
        return []

    results = []
    events  = data.get("events", [])

    # Walk backwards through schedule to get most recent games first
    for event in reversed(events):
        comps = (event.get("competitions") or [{}])[0]
        competitors = comps.get("competitors", [])
        if len(competitors) < 2:
            continue

        # Find which competitor is our team
        our_side = next((c for c in competitors
                         if str(c.get("team", {}).get("id", "")) == str(team_id)), None)
        opp_side = next((c for c in competitors
                         if str(c.get("team", {}).get("id", "")) != str(team_id)), None)

        if not our_side or not opp_side:
            continue

        # Only include completed games
        status = event.get("status", {}).get("type", {}).get("name", "")
        if status not in ("STATUS_FINAL",):
            continue

        try:
            our_score = int(our_side.get("score", 0))
            opp_score = int(opp_side.get("score", 0))
        except (ValueError, TypeError):
            continue

        location = "home"
        if our_side.get("homeAway") == "away":
            location = "away"
        if comps.get("neutralSite", False):
            location = "neutral"

        results.append({
            "team_id":    team_id,
            "game_date":  event.get("date", ""),
            "opponent":   opp_side.get("team", {}).get("displayName", "Unknown"),
            "result":     "W" if our_side.get("winner") else "L",
            "team_score": our_score,
            "opp_score":  opp_score,
            "point_diff": our_score - opp_score,
            "location":   location,
            "fetched_at": datetime.utcnow().isoformat(),
        })

        if len(results) >= limit:
            break

    logger.info(f"Fetched {len(results)} recent games for team {team_id}.")
    return results


# ── Save to DB ─────────────────────────────────────────────

def save_team_to_db(team_info: dict):
    """Save a team's basic info to the local database."""
    conn = get_connection()
    conn.execute("""
        INSERT INTO teams (team_id, name, abbrev, conference, wins, losses, logo_url, fetched_at)
        VALUES (:team_id, :name, :abbrev, :conference, :wins, :losses, :logo_url, :fetched_at)
        ON CONFLICT(team_id) DO UPDATE SET
            name = excluded.name,
            abbrev = excluded.abbrev,
            conference = excluded.conference,
            wins = excluded.wins,
            losses = excluded.losses,
            logo_url = excluded.logo_url,
            fetched_at = excluded.fetched_at
    """, team_info)
    conn.commit()
    conn.close()


def save_recent_games_to_db(games: list):
    """Save a list of recent game results to the database."""
    if not games:
        return
    conn = get_connection()
    # Delete old entries for this team first to avoid duplicates
    team_id = games[0]["team_id"]
    conn.execute("DELETE FROM recent_games WHERE team_id = ?", (team_id,))
    conn.executemany("""
        INSERT INTO recent_games
            (team_id, game_date, opponent, result, team_score, opp_score, point_diff, location, fetched_at)
        VALUES
            (:team_id, :game_date, :opponent, :result, :team_score, :opp_score, :point_diff, :location, :fetched_at)
    """, games)
    conn.commit()
    conn.close()


def load_recent_games_from_db(team_id: str) -> list:
    """Load cached recent games for a team from the database."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT * FROM recent_games
        WHERE team_id = ?
        ORDER BY game_date DESC
        LIMIT 10
    """, (team_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
