<img width="1181" height="336" alt="image" src="https://github.com/user-attachments/assets/ca8b8550-846b-446a-8161-af586391a8b6" />

# Mimiclaw Python

Python port of the Mimiclaw ESP32-S3 AI agent. A personal AI assistant with tool use (web search, file ops, cron scheduling) that runs in the terminal and optionally via WebSocket.

## Features

- **ReAct agent loop** with tool calling (Anthropic Claude / OpenAI GPT)
- **Terminal I/O** — interactive chat via stdin/stdout
- **WebSocket gateway** — remote clients on port 18789
- **Tools**: web_search, get_current_time, read_file, write_file, edit_file, list_dir, cron_add, cron_list, cron_remove
- **Memory**: long-term (MEMORY.md) and daily notes
- **Skills**: pluggable capability files
- **Cron service**: recurring and one-shot scheduled tasks
- **Heartbeat**: periodic check of HEARTBEAT.md for tasks

## Setup

```bash
python -m venv venv
source venv/bin/activate   # or venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env
# Edit .env: set MIMI_API_KEY and optionally MIMI_SEARCH_KEY
```

## Run

```bash
python -m mimiclaw
```

## Configuration

| Variable | Description |
|----------|-------------|
| `MIMI_API_KEY` | Anthropic or OpenAI API key |
| `MIMI_MODEL` | Model ID (default: claude-opus-4-5 for Anthropic) |
| `MIMI_MODEL_PROVIDER` | `anthropic` or `openai` |
| `MIMI_SEARCH_KEY` | Brave Search API key (optional) |
| `MIMI_PROXY_HOST` | HTTP proxy host (optional) |
| `MIMI_PROXY_PORT` | HTTP proxy port (optional) |
| `MIMI_TIMEZONE` | POSIX timezone (e.g. UTC, PST8PDT) |
| `MIMI_WS_PORT` | WebSocket server port (default: 18789) |
| `MIMI_DATA_DIR` | Data directory (default: ./data) |

## Data Layout

```
data/
  config/
    SOUL.md      # AI personality
    USER.md      # User profile
  memory/
    MEMORY.md    # Long-term memory
    YYYY-MM-DD.md # Daily notes
  sessions/
    terminal_main.jsonl  # Conversation history
  skills/
    weather.md
    daily-briefing.md
  cron.json
  HEARTBEAT.md
```
