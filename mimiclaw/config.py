"""Configuration loaded from .env (replaces mimi_config.h + mimi_secrets.h)."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Channel constants
CHAN_TERMINAL = "terminal"
CHAN_WEBSOCKET = "websocket"
CHAN_SYSTEM = "system"

# Data directory (relative to project root or cwd)
_data_dir = os.getenv("MIMI_DATA_DIR", "./data")
DATA_DIR = Path(_data_dir).resolve()
DATA_BASE = str(DATA_DIR)
CONFIG_DIR = DATA_DIR / "config"
MEMORY_DIR = DATA_DIR / "memory"
SESSION_DIR = DATA_DIR / "sessions"
SKILLS_DIR = DATA_DIR / "skills"

# File paths
MEMORY_FILE = MEMORY_DIR / "MEMORY.md"
SOUL_FILE = CONFIG_DIR / "SOUL.md"
USER_FILE = CONFIG_DIR / "USER.md"
CRON_FILE = DATA_DIR / "cron.json"
HEARTBEAT_FILE = DATA_DIR / "HEARTBEAT.md"

# Agent
AGENT_MAX_HISTORY = 20
AGENT_MAX_TOOL_ITER = 10
MAX_TOOL_CALLS = 4
AGENT_SEND_WORKING_STATUS = True

# LLM
API_KEY = os.getenv("MIMI_API_KEY", "")
MODEL = os.getenv("MIMI_MODEL") or "claude-opus-4-5"
MODEL_PROVIDER = os.getenv("MIMI_MODEL_PROVIDER", "anthropic").lower()
LLM_MAX_TOKENS = 4096
ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"

# Search
SEARCH_KEY = os.getenv("MIMI_SEARCH_KEY", "")

# Proxy
PROXY_HOST = os.getenv("MIMI_PROXY_HOST", "")
PROXY_PORT = os.getenv("MIMI_PROXY_PORT", "")

# Timezone
TIMEZONE = os.getenv("MIMI_TIMEZONE", "UTC")

# Message bus
BUS_QUEUE_LEN = 16

# Session
SESSION_MAX_MSGS = 20

# Cron
CRON_MAX_JOBS = 16
CRON_CHECK_INTERVAL_SEC = 60

# Heartbeat
HEARTBEAT_INTERVAL_SEC = 30 * 60

# WebSocket
WS_PORT = int(os.getenv("MIMI_WS_PORT", "18789"))
WS_MAX_CLIENTS = 4

# Context buffer size (bytes)
CONTEXT_BUF_SIZE = 16 * 1024


def proxy_url() -> str | None:
    """Return proxy URL if configured, else None."""
    if PROXY_HOST and PROXY_PORT:
        return f"http://{PROXY_HOST}:{PROXY_PORT}"
    return None
