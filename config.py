"""
config.py
─────────────────────────────────────────────────────────────
Central configuration for the entire app.

All settings live here so you only need to change one file
when you want to tweak something. Think of this as the
"control panel" for the whole project.
─────────────────────────────────────────────────────────────
"""

import os
from dotenv import load_dotenv

# Load values from your .env file into the environment
load_dotenv()


# ── App Identity ───────────────────────────────────────────
APP_TITLE = os.getenv("APP_TITLE", "🏀 March Madness Predictor")
APP_ICON  = os.getenv("APP_ICON",  "🏀")

# ── Database ───────────────────────────────────────────────
# SQLite file where we cache all fetched data
DB_PATH = os.getenv("DB_PATH", "data/march_madness.db")

# ── Logging ────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE  = "logs/app.log"

# ── Data Freshness ─────────────────────────────────────────
# If cached data is older than this many hours, show a stale warning
DATA_FRESHNESS_HOURS = int(os.getenv("DATA_FRESHNESS_HOURS", 6))

# Data older than this many hours triggers a RED warning (very stale)
DATA_CRITICAL_HOURS = 24

# ── KenPom / Efficiency Data ───────────────────────────────
# If you have a KenPom CSV export, put the file path here.
# If blank, the app uses Barttorvik (free) as the source.
KENPOM_CSV_PATH = os.getenv("KENPOM_CSV_PATH", "")

# ── ESPN API ───────────────────────────────────────────────
# ESPN has a free unofficial API — no key required!
ESPN_BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball"
ESPN_SCOREBOARD  = f"{ESPN_BASE}/scoreboard"
ESPN_TEAMS       = f"{ESPN_BASE}/teams"
ESPN_RANKINGS    = f"{ESPN_BASE}/rankings"

# Request timeout in seconds
REQUEST_TIMEOUT = 12

# ── Barttorvik (Free KenPom Alternative) ──────────────────
# T-Rank ratings from barttorvik.com — no login needed
BARTTORVIK_BASE  = "https://barttorvik.com"
BARTTORVIK_TRANK = f"{BARTTORVIK_BASE}/trank.php?json=1"

# ── Model Weights ──────────────────────────────────────────
# These control how much each factor contributes to the final
# win probability. They must add up to 1.0.
# You can adjust these in the Streamlit settings panel too.
MODEL_WEIGHTS = {
    "adj_efficiency_margin": 0.35,   # KenPom-style net rating (biggest factor)
    "recent_form_5":         0.20,   # Last 5 games trend
    "recent_form_10":        0.15,   # Last 10 games trend
    "matchup_edge":          0.15,   # AdjO vs AdjD mismatch
    "opponent_quality":      0.10,   # Strength of schedule context
    "injury_factor":         0.05,   # Injury / availability penalty
}

# ── Confidence Tiers ───────────────────────────────────────
# These thresholds define how confident we are in a prediction
CONFIDENCE_HIGH   = 0.70   # Win prob >= 70% → High confidence
CONFIDENCE_MEDIUM = 0.55   # Win prob >= 55% → Medium confidence
# Below 55% → Low confidence (true toss-up)

# ── Upset Alert Threshold ──────────────────────────────────
# Flag as potential upset if a higher-seeded team has >= this
# probability of winning
UPSET_THRESHOLD = 0.40

# ── Seed Definitions ──────────────────────────────────────
# Standard 64-team bracket regions
BRACKET_REGIONS = ["East", "West", "South", "Midwest"]

# Expected first-round matchups by seed
FIRST_ROUND_MATCHUPS = [
    (1, 16), (8, 9), (5, 12), (4, 13),
    (6, 11), (3, 14), (7, 10), (2, 15),
]

# ── UI Colors ─────────────────────────────────────────────
COLOR_WIN     = "#28a745"   # Green for predicted winner
COLOR_UPSET   = "#ffc107"   # Amber for upset alerts
COLOR_STALE   = "#dc3545"   # Red for stale/missing data
COLOR_NEUTRAL = "#6c757d"   # Gray for neutral info
