"""
database/db.py
─────────────────────────────────────────────────────────────
SQLite database layer.

This file handles:
  - Creating the database tables on first run
  - Saving fetched data so we don't hammer APIs every refresh
  - Checking whether cached data is still fresh enough to use
  - Recording when each source was last updated

Think of this as our local "memory" — we store everything
we fetch so the app is fast and doesn't break if a website
is temporarily down.
─────────────────────────────────────────────────────────────
"""

import sqlite3
import json
import os
from datetime import datetime, timedelta
from typing import Optional

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import DB_PATH, DATA_FRESHNESS_HOURS
from utils.logger import get_logger

logger = get_logger(__name__)


def get_connection() -> sqlite3.Connection:
    """
    Open (or create) the SQLite database file and return a connection.
    We enable row_factory so rows come back as dict-like objects
    instead of plain tuples — much easier to work with.
    """
    # Make sure the data/ folder exists
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row   # rows behave like dicts
    conn.execute("PRAGMA journal_mode=WAL")  # safer concurrent writes
    return conn


def initialize_db():
    """
    Create all the tables we need if they don't exist yet.
    Safe to call every time the app starts — it won't overwrite data.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # ── Table: teams ──────────────────────────────────────
    # Stores basic team info pulled from ESPN
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS teams (
            team_id     TEXT PRIMARY KEY,
            name        TEXT NOT NULL,
            abbrev      TEXT,
            conference  TEXT,
            wins        INTEGER DEFAULT 0,
            losses      INTEGER DEFAULT 0,
            seed        INTEGER,
            region      TEXT,
            logo_url    TEXT,
            fetched_at  TEXT NOT NULL
        )
    """)

    # ── Table: efficiency_ratings ─────────────────────────
    # Stores KenPom-style metrics (from Barttorvik or CSV import)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS efficiency_ratings (
            team_id     TEXT PRIMARY KEY,
            team_name   TEXT NOT NULL,
            adj_o       REAL,    -- Adjusted Offensive Efficiency
            adj_d       REAL,    -- Adjusted Defensive Efficiency
            adj_em      REAL,    -- Adjusted Efficiency Margin (net rating)
            adj_t       REAL,    -- Adjusted Tempo (possessions per 40 min)
            luck        REAL,    -- Luck factor
            pyth_exp    REAL,    -- Pythagorean expected win %
            sos         REAL,    -- Strength of Schedule
            source      TEXT,    -- "barttorvik", "kenpom_csv", etc.
            fetched_at  TEXT NOT NULL
        )
    """)

    # ── Table: recent_games ───────────────────────────────
    # Stores recent game results for trend analysis
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recent_games (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            team_id     TEXT NOT NULL,
            game_date   TEXT,
            opponent    TEXT,
            result      TEXT,    -- "W" or "L"
            team_score  INTEGER,
            opp_score   INTEGER,
            point_diff  INTEGER,
            location    TEXT,    -- "home", "away", "neutral"
            fetched_at  TEXT NOT NULL
        )
    """)

    # ── Table: injuries ───────────────────────────────────
    # Stores injury / availability news
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS injuries (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            team_id     TEXT,
            player_name TEXT,
            status      TEXT,    -- "Out", "Questionable", "Day-to-day"
            description TEXT,
            fetched_at  TEXT NOT NULL
        )
    """)

    # ── Table: data_freshness ─────────────────────────────
    # Tracks when each data source was last successfully updated
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS data_freshness (
            source_name  TEXT PRIMARY KEY,
            last_updated TEXT NOT NULL,
            record_count INTEGER DEFAULT 0,
            status       TEXT DEFAULT 'ok'  -- "ok", "stale", "error"
        )
    """)

    # ── Table: predictions ────────────────────────────────
    # Stores generated predictions so you can track your paper bracket
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            team_a        TEXT NOT NULL,
            team_b        TEXT NOT NULL,
            team_a_prob   REAL,
            team_b_prob   REAL,
            predicted_win TEXT,
            confidence    TEXT,    -- "Low", "Medium", "High"
            top_reasons   TEXT,    -- JSON list of strings
            model_weights TEXT,    -- JSON dict of weights used
            created_at    TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()
    logger.info("Database initialized successfully.")


def record_freshness(source_name: str, record_count: int, status: str = "ok"):
    """
    Update the last-updated timestamp for a given data source.
    Call this after every successful data fetch.
    """
    conn = get_connection()
    conn.execute("""
        INSERT INTO data_freshness (source_name, last_updated, record_count, status)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(source_name) DO UPDATE SET
            last_updated = excluded.last_updated,
            record_count = excluded.record_count,
            status       = excluded.status
    """, (source_name, datetime.utcnow().isoformat(), record_count, status))
    conn.commit()
    conn.close()


def get_freshness(source_name: str) -> Optional[dict]:
    """
    Get the last-updated info for a data source.
    Returns None if the source has never been fetched.
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM data_freshness WHERE source_name = ?", (source_name,)
    ).fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def is_data_fresh(source_name: str, max_hours: int = DATA_FRESHNESS_HOURS) -> bool:
    """
    Returns True if the source's data is recent enough to trust.
    Returns False if it's stale or was never fetched.
    """
    info = get_freshness(source_name)
    if not info:
        return False   # Never fetched at all

    last_updated = datetime.fromisoformat(info["last_updated"])
    age          = datetime.utcnow() - last_updated
    return age < timedelta(hours=max_hours)


def get_all_freshness() -> list:
    """Return freshness records for ALL sources (used in the UI dashboard)."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM data_freshness ORDER BY source_name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_json_blob(table: str, key: str, data: dict):
    """
    A simple generic key-value store for JSON blobs.
    Used for saving things like full bracket states.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {table}_blobs (
            key        TEXT PRIMARY KEY,
            value      TEXT,
            updated_at TEXT
        )
    """)
    cursor.execute(f"""
        INSERT INTO {table}_blobs (key, value, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET
            value = excluded.value, updated_at = excluded.updated_at
    """, (key, json.dumps(data), datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()


def load_json_blob(table: str, key: str) -> Optional[dict]:
    """Load a previously saved JSON blob."""
    conn = get_connection()
    try:
        row = conn.execute(
            f"SELECT value FROM {table}_blobs WHERE key = ?", (key,)
        ).fetchone()
        conn.close()
        return json.loads(row["value"]) if row else None
    except Exception:
        conn.close()
        return None
