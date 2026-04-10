"""
adapters/kenpom_adapter.py
─────────────────────────────────────────────────────────────
KenPom CSV Adapter

If you have a KenPom subscription ($20/year at kenpom.com),
you can export their ratings as a CSV and drop it in this
project. This adapter reads that file and loads the data
into our database in the same format as Barttorvik — so the
rest of the model doesn't care which source was used.

How to export KenPom data:
  1. Log in at kenpom.com
  2. Go to the main ratings table
  3. Click "Export to CSV" (top right of the table)
  4. Save the file as "kenpom.csv" in the project root
  5. Set KENPOM_CSV_PATH=kenpom.csv in your .env file

Expected CSV columns (KenPom's standard export format):
  Team, Conference, W-L, AdjEM, AdjO, AdjD, AdjT, Luck,
  SOS AdjEM, OppO, OppD, NCSOS

If your CSV has different column names, update the
COLUMN_MAP dict below to match.
─────────────────────────────────────────────────────────────
"""

import csv
import math
import os
from datetime import datetime
from typing import Optional

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import KENPOM_CSV_PATH
from database.db import get_connection, record_freshness
from utils.logger import get_logger

logger = get_logger(__name__)


# ── Column mapping ─────────────────────────────────────────
# Maps KenPom CSV column names → our internal field names.
# If your export uses different headers, update this dict.
COLUMN_MAP = {
    "Team":        "team_name",
    "Conference":  "conference",
    "AdjEM":       "adj_em",
    "AdjO":        "adj_o",
    "AdjD":        "adj_d",
    "AdjT":        "adj_t",
    "Luck":        "luck",
    "SOS AdjEM":   "sos",
}

# Columns we absolutely need — if these are missing, we abort
REQUIRED_COLUMNS = {"Team", "AdjO", "AdjD", "AdjEM"}


def is_kenpom_available() -> bool:
    """Returns True if a KenPom CSV file is configured and exists."""
    return bool(KENPOM_CSV_PATH) and os.path.isfile(KENPOM_CSV_PATH)


def load_kenpom_csv(filepath: str = None) -> list:
    """
    Read the KenPom CSV export and return a list of team dicts
    in our standard efficiency_ratings format.

    filepath: path to the CSV file (defaults to KENPOM_CSV_PATH from .env)
    """
    path = filepath or KENPOM_CSV_PATH
    if not path:
        logger.info("No KenPom CSV path configured. Using Barttorvik instead.")
        return []
    if not os.path.isfile(path):
        logger.warning(f"KenPom CSV not found at: {path}")
        return []

    logger.info(f"Loading KenPom data from: {path}")
    ratings = []

    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = set(reader.fieldnames or [])

        # Validate that we have the required columns
        missing = REQUIRED_COLUMNS - headers
        if missing:
            logger.error(f"KenPom CSV is missing required columns: {missing}")
            logger.error(f"Found columns: {headers}")
            return []

        for i, row in enumerate(reader, start=1):
            try:
                team_name = row.get("Team", "").strip()
                if not team_name:
                    continue

                adj_o  = _safe_float(row.get("AdjO"))
                adj_d  = _safe_float(row.get("AdjD"))
                adj_em = _safe_float(row.get("AdjEM"))
                adj_t  = _safe_float(row.get("AdjT"))
                luck   = _safe_float(row.get("Luck"))
                sos    = _safe_float(row.get("SOS AdjEM"))

                # If AdjEM is missing but AdjO and AdjD exist, compute it
                if adj_em is None and adj_o is not None and adj_d is not None:
                    adj_em = round(adj_o - adj_d, 2)

                # Compute Pythagorean expected win %
                pyth_exp = None
                if adj_em is not None:
                    pyth_exp = round(1 / (1 + math.exp(-adj_em / 10)), 4)

                ratings.append({
                    "team_name":  team_name,
                    "conference": row.get("Conference", "").strip(),
                    "adj_o":      adj_o,
                    "adj_d":      adj_d,
                    "adj_em":     adj_em,
                    "adj_t":      adj_t,
                    "luck":       luck,
                    "pyth_exp":   pyth_exp,
                    "sos":        sos,
                    "source":     "kenpom_csv",
                    "fetched_at": datetime.utcnow().isoformat(),
                })
            except Exception as e:
                logger.warning(f"Skipping row {i} in KenPom CSV: {e}")
                continue

    logger.info(f"Loaded {len(ratings)} teams from KenPom CSV.")
    return ratings


def save_kenpom_to_db(ratings: list):
    """
    Save KenPom CSV ratings to our SQLite database.
    This replaces any existing KenPom entries.
    """
    if not ratings:
        return

    conn = get_connection()
    conn.execute("DELETE FROM efficiency_ratings WHERE source = 'kenpom_csv'")
    conn.executemany("""
        INSERT INTO efficiency_ratings
            (team_id, team_name, adj_o, adj_d, adj_em, adj_t, luck, pyth_exp, sos, source, fetched_at)
        VALUES
            (:team_name, :team_name, :adj_o, :adj_d, :adj_em, :adj_t, :luck, :pyth_exp, :sos, :source, :fetched_at)
    """, ratings)
    conn.commit()
    conn.close()

    record_freshness("kenpom_csv", len(ratings))
    logger.info(f"Saved {len(ratings)} KenPom ratings to database.")


def load_and_save_kenpom(filepath: str = None) -> int:
    """
    Convenience function: load KenPom CSV and save to DB in one call.
    Returns the number of teams loaded (0 if file not found or invalid).
    """
    ratings = load_kenpom_csv(filepath)
    if ratings:
        save_kenpom_to_db(ratings)
    return len(ratings)


# ── Utility ────────────────────────────────────────────────

def _safe_float(value) -> Optional[float]:
    """Convert a value to float, return None if conversion fails."""
    try:
        return float(str(value).replace(",", "").strip())
    except (ValueError, TypeError):
        return None
