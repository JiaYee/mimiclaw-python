"""Tool registry and dispatch (replaces tools/tool_registry.c)."""

import json
import logging
from dataclasses import dataclass
from typing import Callable

from mimiclaw.tools import cron_tools, files, get_time, web_search

logger = logging.getLogger(__name__)


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    execute: Callable[[str], str]


_tools: list[Tool] = []
_tools_json: str | None = None


def _register(tool: Tool) -> None:
    _tools.append(tool)
    logger.info("Registered tool: %s", tool.name)


def _build_tools_json() -> str:
    arr = []
    for t in _tools:
        obj = {
            "name": t.name,
            "description": t.description,
            "input_schema": t.input_schema,
        }
        arr.append(obj)
    return json.dumps(arr, separators=(",", ":"))


def init() -> None:
    """Initialize tool registry and register all built-in tools."""
    global _tools, _tools_json
    _tools = []

    _register(
        Tool(
            name="web_search",
            description="Search the web for current information. Use this when you need up-to-date facts, news, weather, or anything beyond your training data.",
            input_schema={
                "type": "object",
                "properties": {"query": {"type": "string", "description": "The search query"}},
                "required": ["query"],
            },
            execute=web_search.execute,
        )
    )
    _register(
        Tool(
            name="get_current_time",
            description="Get the current date and time. Call this when you need to know what time or date it is.",
            input_schema={"type": "object", "properties": {}, "required": []},
            execute=get_time.execute,
        )
    )
    _register(
        Tool(
            name="read_file",
            description="Read a file from the data directory. Path must be relative to data/ (e.g. config/SOUL.md, memory/MEMORY.md).",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to data directory, e.g. config/SOUL.md",
                    }
                },
                "required": ["path"],
            },
            execute=files.read_file_execute,
        )
    )
    _register(
        Tool(
            name="write_file",
            description="Write or overwrite a file in the data directory.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path relative to data directory"},
                    "content": {"type": "string", "description": "File content to write"},
                },
                "required": ["path", "content"],
            },
            execute=files.write_file_execute,
        )
    )
    _register(
        Tool(
            name="edit_file",
            description="Find and replace text in a file. Replaces first occurrence of old_string with new_string.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path relative to data directory"},
                    "old_string": {"type": "string", "description": "Text to find"},
                    "new_string": {"type": "string", "description": "Replacement text"},
                },
                "required": ["path", "old_string", "new_string"],
            },
            execute=files.edit_file_execute,
        )
    )
    _register(
        Tool(
            name="list_dir",
            description="List files in the data directory, optionally filtered by path prefix.",
            input_schema={
                "type": "object",
                "properties": {
                    "prefix": {
                        "type": "string",
                        "description": "Optional path prefix filter, e.g. memory/",
                    }
                },
                "required": [],
            },
            execute=files.list_dir_execute,
        )
    )
    _register(
        Tool(
            name="cron_add",
            description="Schedule a recurring or one-shot task. The message will trigger an agent turn when the job fires.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Short name for the job"},
                    "schedule_type": {
                        "type": "string",
                        "description": "'every' for recurring interval or 'at' for one-shot at a unix timestamp",
                    },
                    "interval_s": {
                        "type": "integer",
                        "description": "Interval in seconds (required for 'every')",
                    },
                    "at_epoch": {
                        "type": "integer",
                        "description": "Unix timestamp to fire at (required for 'at')",
                    },
                    "message": {
                        "type": "string",
                        "description": "Message to inject when the job fires",
                    },
                    "channel": {
                        "type": "string",
                        "description": "Reply channel: 'terminal' or 'websocket'",
                    },
                    "chat_id": {
                        "type": "string",
                        "description": "Reply chat_id (required for terminal/websocket)",
                    },
                },
                "required": ["name", "schedule_type", "message"],
            },
            execute=cron_tools.cron_add_execute,
        )
    )
    _register(
        Tool(
            name="cron_list",
            description="List all scheduled cron jobs with their status, schedule, and IDs.",
            input_schema={"type": "object", "properties": {}, "required": []},
            execute=cron_tools.cron_list_execute,
        )
    )
    _register(
        Tool(
            name="cron_remove",
            description="Remove a scheduled cron job by its ID.",
            input_schema={
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "The 8-character job ID to remove"}
                },
                "required": ["job_id"],
            },
            execute=cron_tools.cron_remove_execute,
        )
    )

    _tools_json = _build_tools_json()
    logger.info("Tool registry initialized")


def get_tools_json() -> str:
    """Return pre-built tools JSON array string for API request."""
    return _tools_json or "[]"


def execute(name: str, input_json: str) -> str:
    """Execute tool by name. Returns result string."""
    for t in _tools:
        if t.name == name:
            logger.info("Executing tool: %s", name)
            return t.execute(input_json)
    logger.warning("Unknown tool: %s", name)
    return f"Error: unknown tool '{name}'"
