"""
utils/logger.py
─────────────────────────────────────────────────────────────
Sets up logging for the entire app.

Logging means we write messages to a file AND the console
so you can see exactly what the app is doing at every step.
This is super helpful for debugging when something breaks.
─────────────────────────────────────────────────────────────
"""

import logging
import os
import sys
from config import LOG_LEVEL, LOG_FILE


def get_logger(name: str) -> logging.Logger:
    """
    Create (or retrieve) a named logger.

    Usage in any module:
        from utils.logger import get_logger
        logger = get_logger(__name__)
        logger.info("Something happened")
        logger.warning("Something looks off")
        logger.error("Something broke!")
    """

    # Make sure the logs folder exists before we try to write to it
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

    logger = logging.getLogger(name)

    # Don't add duplicate handlers if this logger already exists
    if logger.handlers:
        return logger

    # Convert string like "INFO" to the actual logging level number
    level = getattr(logging, LOG_LEVEL.upper(), logging.INFO)
    logger.setLevel(level)

    # Format: timestamp  |  module name  |  level  |  message
    fmt = logging.Formatter(
        "%(asctime)s | %(name)-30s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # ── Handler 1: Write to log file ──────────────────────
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    # ── Handler 2: Print to terminal ──────────────────────
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    return logger
