"""Terminal input/output channel (replaces telegram/)."""

import asyncio
import logging
import sys

from mimiclaw.bus import MimiMsg, push_inbound
from mimiclaw.config import CHAN_TERMINAL

logger = logging.getLogger(__name__)

CHAT_ID = "main"


def _read_stdin_sync() -> str | None:
    """Read a line from stdin (blocking). Returns None on EOF."""
    try:
        line = sys.stdin.readline()
        if not line:
            return None
        return line.rstrip("\n\r")
    except (EOFError, KeyboardInterrupt):
        return None


async def _stdin_reader() -> None:
    """Read lines from stdin and push to inbound queue."""
    loop = asyncio.get_event_loop()
    while True:
        line = await loop.run_in_executor(None, _read_stdin_sync)
        if line is None:
            break
        if not line.strip():
            continue
        msg = MimiMsg(channel=CHAN_TERMINAL, chat_id=CHAT_ID, content=line)
        await push_inbound(msg)
        logger.debug("Terminal input pushed: %.40s...", line[:40])


async def start() -> None:
    """Start terminal stdin reader."""
    asyncio.create_task(_stdin_reader())
    logger.info("Terminal channel started")
    print("Mimiclaw ready. Type your message and press Enter.", flush=True)
