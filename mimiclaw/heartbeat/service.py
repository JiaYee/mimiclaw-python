"""Heartbeat service (replaces heartbeat/heartbeat.c)."""

import asyncio
import logging
import re

from mimiclaw.bus import MimiMsg, push_inbound
from mimiclaw.config import CHAN_SYSTEM, HEARTBEAT_FILE, HEARTBEAT_INTERVAL_SEC

logger = logging.getLogger(__name__)

HEARTBEAT_PROMPT = (
    f"Read {HEARTBEAT_FILE} and follow any instructions or tasks listed there. "
    "If nothing needs attention, reply with just: HEARTBEAT_OK"
)

_task: asyncio.Task | None = None


def _has_tasks() -> bool:
    """Check if HEARTBEAT.md has unchecked task items (- [ ] or * [ ])."""
    if not HEARTBEAT_FILE.exists():
        return False
    try:
        text = HEARTBEAT_FILE.read_text(encoding="utf-8")
    except Exception:
        return False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            continue
        # Unchecked checkbox: - [ ] or * [ ]
        if re.search(r"^[-*]\s*\[\s*\]", stripped):
            return True
    return False


async def _send_heartbeat() -> bool:
    """Push heartbeat message to agent if HEARTBEAT.md has tasks."""
    if not _has_tasks():
        return False
    msg = MimiMsg(channel=CHAN_SYSTEM, chat_id="heartbeat", content=HEARTBEAT_PROMPT)
    await push_inbound(msg)
    logger.info("Triggered agent check")
    return True


async def _heartbeat_loop() -> None:
    """Periodic heartbeat check."""
    while True:
        await asyncio.sleep(HEARTBEAT_INTERVAL_SEC)
        await _send_heartbeat()


def init() -> None:
    """Initialize heartbeat service."""
    logger.info(
        "Heartbeat service initialized (file: %s, interval: %ds)",
        HEARTBEAT_FILE,
        HEARTBEAT_INTERVAL_SEC,
    )


async def start() -> None:
    """Start heartbeat background task."""
    global _task
    if _task:
        logger.warning("Heartbeat task already running")
        return
    _task = asyncio.create_task(_heartbeat_loop())
    logger.info("Heartbeat started (every %d min)", HEARTBEAT_INTERVAL_SEC // 60)


def stop() -> None:
    """Stop heartbeat task."""
    global _task
    if _task:
        _task.cancel()
        _task = None
        logger.info("Heartbeat stopped")
