"""Session manager: JSONL per chat_id (replaces memory/session_mgr.c)."""

import json
import logging
import time
from pathlib import Path

from mimiclaw.config import SESSION_DIR, SESSION_MAX_MSGS

logger = logging.getLogger(__name__)


def _session_path(chat_id: str) -> Path:
    """Return path for session file. Use 'terminal_main' for default terminal chat."""
    if not chat_id:
        chat_id = "terminal_main"
    return SESSION_DIR / f"terminal_{chat_id}.jsonl"


def init() -> None:
    """Initialize session manager."""
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Session manager initialized at %s", SESSION_DIR)


def append(chat_id: str, role: str, content: str) -> None:
    """Append a message to the session file."""
    path = _session_path(chat_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    obj = {"role": role, "content": content, "ts": int(time.time())}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    logger.debug("Session appended for chat %s", chat_id)


def get_history_json(chat_id: str, max_msgs: int = SESSION_MAX_MSGS) -> list[dict]:
    """
    Load session history as list of {role, content} dicts.
    Uses ring buffer to keep last max_msgs messages.
    """
    path = _session_path(chat_id)
    if not path.exists():
        return []

    messages: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                role = obj.get("role")
                content = obj.get("content")
                if role and content is not None:
                    messages.append({"role": role, "content": content})
            except json.JSONDecodeError:
                continue

    # Ring buffer: keep last max_msgs
    if len(messages) > max_msgs:
        messages = messages[-max_msgs:]

    return messages


def clear(chat_id: str) -> bool:
    """Delete session file. Returns True if removed."""
    path = _session_path(chat_id)
    if path.exists():
        path.unlink()
        logger.info("Session cleared for chat %s", chat_id)
        return True
    return False


def list_sessions() -> list[str]:
    """List all session chat_ids (filenames without prefix/suffix)."""
    if not SESSION_DIR.exists():
        return []
    ids = []
    for p in SESSION_DIR.glob("terminal_*.jsonl"):
        name = p.stem
        if name.startswith("terminal_"):
            ids.append(name[9:])  # strip "terminal_"
    return ids
