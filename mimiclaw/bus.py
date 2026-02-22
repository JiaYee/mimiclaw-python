"""Message bus with asyncio queues (replaces bus/message_bus.c)."""

import asyncio
import logging
from dataclasses import dataclass

from mimiclaw.config import BUS_QUEUE_LEN

logger = logging.getLogger(__name__)


@dataclass
class MimiMsg:
    """Message carried by inbound/outbound queues."""

    channel: str
    chat_id: str
    content: str


_inbound: asyncio.Queue[MimiMsg] | None = None
_outbound: asyncio.Queue[MimiMsg] | None = None


def init() -> None:
    """Initialize message bus queues."""
    global _inbound, _outbound
    _inbound = asyncio.Queue(maxsize=BUS_QUEUE_LEN)
    _outbound = asyncio.Queue(maxsize=BUS_QUEUE_LEN)
    logger.info("Message bus initialized (queue depth %d)", BUS_QUEUE_LEN)


async def push_inbound(msg: MimiMsg) -> bool:
    """Push message to inbound queue. Returns False if queue full."""
    if _inbound is None:
        raise RuntimeError("Message bus not initialized")
    try:
        _inbound.put_nowait(msg)
        return True
    except asyncio.QueueFull:
        logger.warning("Inbound queue full, dropping message")
        return False


async def pop_inbound(timeout: float | None = None) -> MimiMsg | None:
    """Pop message from inbound queue. Returns None on timeout."""
    if _inbound is None:
        raise RuntimeError("Message bus not initialized")
    try:
        return await asyncio.wait_for(_inbound.get(), timeout=timeout)
    except asyncio.TimeoutError:
        return None


async def push_outbound(msg: MimiMsg) -> bool:
    """Push message to outbound queue. Returns False if queue full."""
    if _outbound is None:
        raise RuntimeError("Message bus not initialized")
    try:
        _outbound.put_nowait(msg)
        return True
    except asyncio.QueueFull:
        logger.warning("Outbound queue full, dropping message")
        return False


async def pop_outbound(timeout: float | None = None) -> MimiMsg | None:
    """Pop message from outbound queue. Returns None on timeout."""
    if _outbound is None:
        raise RuntimeError("Message bus not initialized")
    try:
        return await asyncio.wait_for(_outbound.get(), timeout=timeout)
    except asyncio.TimeoutError:
        return None
