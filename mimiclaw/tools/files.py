"""File tools: read, write, edit, list (replaces tools/tool_files.c)."""

import json
import logging
from pathlib import Path

from mimiclaw.config import DATA_DIR

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 32 * 1024


def _resolve_path(path: str) -> Path | None:
    """
    Resolve path to a file under DATA_DIR.
    Accepts: config/SOUL.md, memory/MEMORY.md, /spiffs/config/SOUL.md
    Rejects: .. traversal, paths outside DATA_DIR
    """
    if not path:
        return None
    # Normalize: strip /spiffs/ prefix for compatibility
    if path.startswith("/spiffs/"):
        path = path[8:]
    if path.startswith("data/"):
        path = path[5:]
    path = path.lstrip("/")
    if ".." in path:
        return None
    resolved = (DATA_DIR / path).resolve()
    try:
        resolved.relative_to(DATA_DIR.resolve())
    except ValueError:
        return None
    return resolved


def read_file_execute(input_json: str) -> str:
    """Read file. Input: {"path": "config/SOUL.md"}."""
    try:
        data = json.loads(input_json)
        path_str = data.get("path")
    except json.JSONDecodeError:
        return "Error: invalid JSON input"

    resolved = _resolve_path(path_str)
    if not resolved:
        return "Error: path must be under data directory and must not contain '..'"

    if not resolved.exists():
        return f"Error: file not found: {path_str}"

    if not resolved.is_file():
        return f"Error: not a file: {path_str}"

    try:
        content = resolved.read_text(encoding="utf-8")
    except Exception as e:
        return f"Error: cannot read file: {e}"

    if len(content) > MAX_FILE_SIZE:
        content = content[:MAX_FILE_SIZE]
    logger.info("read_file: %s (%d bytes)", path_str, len(content))
    return content


def write_file_execute(input_json: str) -> str:
    """Write file. Input: {"path": "...", "content": "..."}."""
    try:
        data = json.loads(input_json)
        path_str = data.get("path")
        content = data.get("content")
    except json.JSONDecodeError:
        return "Error: invalid JSON input"

    resolved = _resolve_path(path_str)
    if not resolved:
        return "Error: path must be under data directory and must not contain '..'"
    if content is None:
        return "Error: missing 'content' field"

    try:
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(content, encoding="utf-8")
    except Exception as e:
        return f"Error: cannot write file: {e}"

    logger.info("write_file: %s (%d bytes)", path_str, len(content))
    return f"OK: wrote {len(content)} bytes to {path_str}"


def edit_file_execute(input_json: str) -> str:
    """Find-and-replace in file. Input: {"path": "...", "old_string": "...", "new_string": "..."}."""
    try:
        data = json.loads(input_json)
        path_str = data.get("path")
        old_str = data.get("old_string")
        new_str = data.get("new_string")
    except json.JSONDecodeError:
        return "Error: invalid JSON input"

    resolved = _resolve_path(path_str)
    if not resolved:
        return "Error: path must be under data directory and must not contain '..'"
    if not old_str or new_str is None:
        return "Error: missing 'old_string' or 'new_string' field"

    if not resolved.exists():
        return f"Error: file not found: {path_str}"

    try:
        text = resolved.read_text(encoding="utf-8")
    except Exception as e:
        return f"Error: cannot read file: {e}"

    if len(text) > MAX_FILE_SIZE:
        return f"Error: file too large ({len(text)} bytes)"

    if old_str not in text:
        return f"Error: old_string not found in {path_str}"

    new_text = text.replace(old_str, new_str, 1)
    try:
        resolved.write_text(new_text, encoding="utf-8")
    except Exception as e:
        return f"Error: cannot write file: {e}"

    logger.info("edit_file: %s", path_str)
    return f"OK: edited {path_str} (replaced {len(old_str)} bytes with {len(new_str)} bytes)"


def list_dir_execute(input_json: str) -> str:
    """List files. Input: {"prefix": "memory/"} (prefix optional)."""
    try:
        data = json.loads(input_json) if input_json.strip() else {}
        prefix = data.get("prefix", "") if isinstance(data, dict) else ""
    except json.JSONDecodeError:
        prefix = ""

    if prefix and _resolve_path(prefix) is None:
        return "Error: invalid prefix"

    base = DATA_DIR
    if prefix:
        if prefix.startswith("/spiffs/"):
            prefix = prefix[8:]
        if prefix.startswith("data/"):
            prefix = prefix[5:]
        prefix = prefix.strip("/")
        base = DATA_DIR / prefix

    if not base.exists():
        return "(no files found)"

    paths = []
    for p in base.rglob("*"):
        if p.is_file():
            try:
                rel = p.relative_to(DATA_DIR)
                paths.append(str(rel).replace("\\", "/"))
            except ValueError:
                pass

    paths.sort()
    if not paths:
        return "(no files found)"
    output = "\n".join(paths)
    logger.info("list_dir: %d files (prefix=%s)", len(paths), prefix or "(none)")
    return output
