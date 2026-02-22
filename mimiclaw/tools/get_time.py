"""Get current time (replaces tools/tool_get_time.c)."""

import logging
from datetime import datetime

from mimiclaw.config import TIMEZONE

logger = logging.getLogger(__name__)


def execute(input_json: str) -> str:
    """Get current date and time. Input: {}. Returns formatted time string."""
    try:
        tz = __import__("zoneinfo").ZoneInfo(TIMEZONE)
        now = datetime.now(tz=tz)
    except Exception:
        now = datetime.now()

    # Format: 2026-02-22 14:30:00 PST (Sunday)
    formatted = now.strftime("%Y-%m-%d %H:%M:%S %Z (%A)")
    logger.info("get_current_time: %s", formatted)
    return formatted
