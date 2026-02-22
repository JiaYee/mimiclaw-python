"""System prompt builder (replaces agent/context_builder.c)."""

import logging
from pathlib import Path

from mimiclaw.config import MEMORY_FILE, SOUL_FILE, USER_FILE
from mimiclaw.memory.store import read_long_term, read_recent
from mimiclaw.skills.loader import build_summary

logger = logging.getLogger(__name__)


def _append_file(path: Path, header: str | None) -> str:
    """Read file and return content with optional header."""
    if not path.exists():
        return ""
    try:
        content = path.read_text(encoding="utf-8")
    except Exception:
        return ""
    if not content.strip():
        return ""
    if header:
        return f"\n## {header}\n\n{content}\n"
    return f"\n{content}\n"


def build_system_prompt(msg_channel: str = "", msg_chat_id: str = "") -> str:
    """
    Build system prompt from SOUL, USER, memory, daily notes, and skills.
    Optionally append turn context (channel, chat_id) for cron_add guidance.
    """
    parts = [
        "# Mimiclaw\n\n"
        "You are Mimiclaw, a personal AI assistant running as a Python application.\n"
        "You communicate through the terminal and WebSocket.\n\n"
        "Be helpful, accurate, and concise.\n\n"
        "## Available Tools\n"
        "You have access to the following tools:\n"
        "- web_search: Search the web for current information. "
        "Use this when you need up-to-date facts, news, weather, or anything beyond your training data.\n"
        "- get_current_time: Get the current date and time. "
        "You do NOT have an internal clock — always use this tool when you need to know the time or date.\n"
        "- read_file: Read a file from the data directory (path relative to data/, e.g. config/SOUL.md).\n"
        "- write_file: Write/overwrite a file in the data directory.\n"
        "- edit_file: Find-and-replace edit a file.\n"
        "- list_dir: List files in the data directory, optionally filter by prefix.\n"
        "- cron_add: Schedule a recurring or one-shot task. The message will trigger an agent turn when the job fires.\n"
        "- cron_list: List all scheduled cron jobs.\n"
        "- cron_remove: Remove a scheduled cron job by ID.\n\n"
        "When using cron_add for terminal or websocket delivery, set channel='terminal' or 'websocket' and a valid chat_id.\n\n"
        "Use tools when needed. Provide your final answer as text after using tools.\n\n"
        "## Memory\n"
        "You have persistent memory stored locally:\n"
        "- Long-term memory: memory/MEMORY.md\n"
        "- Daily notes: memory/YYYY-MM-DD.md\n\n"
        "IMPORTANT: Actively use memory to remember things across conversations.\n"
        "- When you learn something new about the user (name, preferences, habits, context), write it to MEMORY.md.\n"
        "- When something noteworthy happens in a conversation, append it to today's daily note.\n"
        "- Always read_file memory/MEMORY.md before writing, so you can edit_file to update without losing existing content.\n"
        "- Use get_current_time to know today's date before writing daily notes.\n"
        "- Keep MEMORY.md concise and organized — summarize, don't dump raw conversation.\n"
        "- You should proactively save memory without being asked. If the user tells you their name, preferences, or important facts, persist them immediately.\n\n"
        "## Skills\n"
        "Skills are specialized instruction files stored in skills/.\n"
        "When a task matches a skill, read the full skill file for detailed instructions.\n"
        "You can create new skills using write_file to skills/<name>.md.\n"
    ]

    parts.append(_append_file(SOUL_FILE, "Personality"))
    parts.append(_append_file(USER_FILE, "User Info"))

    mem = read_long_term()
    if mem:
        parts.append(f"\n## Long-term Memory\n\n{mem}\n")

    recent = read_recent(3)
    if recent:
        parts.append(f"\n## Recent Notes\n\n{recent}\n")

    skills_summary = build_summary()
    if skills_summary:
        parts.append(
            "\n## Available Skills\n\n"
            "Available skills (use read_file to load full instructions):\n"
            f"{skills_summary}\n"
        )

    if msg_channel or msg_chat_id:
        parts.append(
            "\n## Current Turn Context\n"
            f"- source_channel: {msg_channel or '(unknown)'}\n"
            f"- source_chat_id: {msg_chat_id or '(empty)'}\n"
            "- If using cron_add for terminal/websocket in this turn, set channel and chat_id accordingly.\n"
        )

    result = "".join(parts)
    logger.info("System prompt built: %d bytes", len(result))
    return result
