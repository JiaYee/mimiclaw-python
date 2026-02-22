"""WebSocket server (replaces gateway/ws_server.c)."""

import asyncio
import json
import logging
from typing import Any

import websockets
from websockets.server import WebSocketServerProtocol

from mimiclaw.bus import MimiMsg, push_inbound
from mimiclaw.config import CHAN_WEBSOCKET, WS_MAX_CLIENTS, WS_PORT

logger = logging.getLogger(__name__)

_clients: dict[str, WebSocketServerProtocol] = {}
_clients_lock = asyncio.Lock()
_server: websockets.WebSocketServer | None = None


async def _handler(ws: WebSocketServerProtocol, path: str) -> None:
    """Handle WebSocket connection."""
    chat_id = f"ws_{id(ws)}"
    async with _clients_lock:
        if len(_clients) >= WS_MAX_CLIENTS:
            await ws.close(4000, "Max clients reached")
            return
        _clients[chat_id] = ws
    logger.info("WebSocket client connected: %s", chat_id)

    try:
        async for raw in ws:
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                logger.warning("Invalid JSON from %s", chat_id)
                continue
            if data.get("type") == "message" and "content" in data:
                cid = data.get("chat_id", chat_id)
                if cid != chat_id:
                    async with _clients_lock:
                        if chat_id in _clients:
                            _clients.pop(chat_id)
                        _clients[cid] = ws
                    chat_id = cid
                content = data["content"]
                if isinstance(content, str):
                    msg = MimiMsg(channel=CHAN_WEBSOCKET, chat_id=chat_id, content=content)
                    await push_inbound(msg)
                    logger.info("WS message from %s: %.40s...", chat_id, content[:40])
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        async with _clients_lock:
            _clients.pop(chat_id, None)
        logger.info("WebSocket client disconnected: %s", chat_id)


async def send_to_client(chat_id: str, text: str) -> None:
    """Send response to WebSocket client by chat_id."""
    async with _clients_lock:
        ws = _clients.get(chat_id)
    if not ws or ws.closed:
        logger.warning("No WS client with chat_id=%s", chat_id)
        raise RuntimeError(f"No WebSocket client: {chat_id}")
    payload = json.dumps(
        {"type": "response", "content": text, "chat_id": chat_id},
        ensure_ascii=False,
    )
    await ws.send(payload)


async def start() -> None:
    """Start WebSocket server. Non-fatal if port is occupied."""
    global _server
    try:
        _server = await websockets.serve(
            _handler,
            "0.0.0.0",
            WS_PORT,
            max_size=2**20,
            ping_interval=30,
            ping_timeout=10,
        )
        logger.info("WebSocket server started on port %d", WS_PORT)
    except OSError as e:
        logger.warning(
            "WebSocket server failed to start on port %d: %s. "
            "Continuing without WebSocket support.",
            WS_PORT, e,
        )


def stop() -> None:
    """Stop WebSocket server."""
    global _server
    if _server:
        _server.close()
        _server = None
        logger.info("WebSocket server stopped")
