"""Memory store: long-term MEMORY.md and daily notes (replaces memory/memory_store.c)."""

import logging
from datetime import datetime, timedelta
from pathlib import Path

from mimiclaw.config import MEMORY_DIR, MEMORY_FILE, TIMEZONE

logger = logging.getLogger(__name__)


def _get_date_str(days_ago: int = 0) -> str:
    """Return date string YYYY-MM-DD for days_ago days in the past."""
    try:
        tz = __import__("zoneinfo").ZoneInfo(TIMEZONE)
        dt = datetime.now(tz=tz) - timedelta(days=days_ago)
    except Exception:
        dt = datetime.now() - timedelta(days=days_ago)
    return dt.strftime("%Y-%m-%d")


def init() -> None:
    """Initialize memory store (ensure directories exist)."""
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Memory store initialized at %s", MEMORY_DIR)


def read_long_term() -> str:
    """Read long-term memory from MEMORY.md. Returns empty string if not found."""
    if not MEMORY_FILE.exists():
        return ""
    try:
        return MEMORY_FILE.read_text(encoding="utf-8")
    except Exception as e:
        logger.error("Cannot read %s: %s", MEMORY_FILE, e)
        return ""


def write_long_term(content: str) -> None:
    """Overwrite long-term memory."""
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_FILE.write_text(content, encoding="utf-8")
    logger.info("Long-term memory updated (%d bytes)", len(content))


def append_today(note: str) -> None:
    """Append a note to today's daily file."""
    date_str = _get_date_str(0)
    path = MEMORY_DIR / f"{date_str}.md"
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    if path.exists():
        with path.open("a", encoding="utf-8") as f:
            f.write(f"\n{note}\n")
    else:
        with path.open("w", encoding="utf-8") as f:
            f.write(f"# {date_str}\n\n{note}\n")
    logger.info("Appended to daily note %s", date_str)


def read_recent(days: int = 3) -> str:
    """Read recent daily notes (last N days). Returns concatenated content."""
    parts = []
    for i in range(days):
        date_str = _get_date_str(i)
        path = MEMORY_DIR / f"{date_str}.md"
        if path.exists():
            try:
                content = path.read_text(encoding="utf-8")
                if content.strip():
                    if parts:
                        parts.append("\n---\n")
                    parts.append(content)
            except Exception as e:
                logger.warning("Cannot read %s: %s", path, e)
    return "".join(parts)
