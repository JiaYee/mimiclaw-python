"""Skills loader and summary builder (replaces skills/skill_loader.c)."""

import logging
from pathlib import Path

from mimiclaw.config import DATA_DIR, SKILLS_DIR

logger = logging.getLogger(__name__)

BUILTIN_WEATHER = """# Weather

Get current weather and forecasts using web_search.

## When to use
When the user asks about weather, temperature, or forecasts.

## How to use
1. Use get_current_time to know the current date
2. Use web_search with a query like "weather in [city] today"
3. Extract temperature, conditions, and forecast from results
4. Present in a concise, friendly format

## Example
User: "What's the weather in Tokyo?"
→ get_current_time
→ web_search "weather Tokyo today February 2026"
→ "Tokyo: 8°C, partly cloudy. High 12°C, low 4°C. Light wind from the north."
"""

BUILTIN_DAILY_BRIEFING = """# Daily Briefing

Compile a personalized daily briefing for the user.

## When to use
When the user asks for a daily briefing, morning update, or "what's new today".
Also useful as a heartbeat/cron task.

## How to use
1. Use get_current_time for today's date
2. Read memory/MEMORY.md for user preferences and context
3. Read today's daily note if it exists
4. Use web_search for relevant news based on user interests
5. Compile a concise briefing covering:
   - Date and time
   - Weather (if location known from USER.md)
   - Relevant news/updates based on user interests
   - Any pending tasks from memory
   - Any scheduled cron jobs

## Format
Keep it brief — 5-10 bullet points max. Use the user's preferred language.
"""

BUILTIN_SKILL_CREATOR = """# Skill Creator

Create new skills for Mimiclaw.

## When to use
When the user asks to create a new skill, teach the bot something, or add a new capability.

## How to create a skill
1. Choose a short, descriptive name (lowercase, hyphens ok)
2. Write a skill file with this structure:
   - `# Title` — clear name
   - Brief description paragraph
   - `## When to use` — trigger conditions
   - `## How to use` — step-by-step instructions
   - `## Example` — concrete example (optional but helpful)
3. Save to `skills/<name>.md` using write_file
4. The skill will be automatically available after the next conversation

## Best practices
- Keep skills concise — the context window is limited
- Focus on WHAT to do, not HOW (the agent is smart)
- Include specific tool calls the agent should use
- Test by asking the agent to use the new skill

## Example
To create a "translate" skill:
write_file path="skills/translate.md" content="# Translate\\n\\nTranslate text between languages.\\n\\n## When to use\\nWhen the user asks to translate text.\\n\\n## How to use\\n1. Identify source and target languages\\n2. Translate directly using your language knowledge\\n3. For specialized terms, use web_search to verify\\n"
"""

BUILTINS = [
    ("weather", BUILTIN_WEATHER),
    ("daily-briefing", BUILTIN_DAILY_BRIEFING),
    ("skill-creator", BUILTIN_SKILL_CREATOR),
]


def _install_builtin(filename: str, content: str) -> None:
    path = SKILLS_DIR / f"{filename}.md"
    if path.exists():
        return
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    logger.info("Installed built-in skill: %s", path)


def init() -> None:
    """Initialize skills system and install built-ins if missing."""
    logger.info("Initializing skills system")
    for filename, content in BUILTINS:
        _install_builtin(filename, content)
    logger.info("Skills system ready (%d built-in)", len(BUILTINS))


def _extract_title(line: str) -> str:
    line = line.strip()
    if line.startswith("# "):
        return line[2:].strip()
    return line


def _extract_description(lines: list[str]) -> str:
    parts = []
    for line in lines[1:]:
        if not line.strip():
            break
        if line.strip().startswith("##"):
            break
        parts.append(line.rstrip())
    return " ".join(parts).strip()


def build_summary() -> str:
    """Build skills summary for system prompt. Returns formatted string."""
    if not SKILLS_DIR.exists():
        return ""
    parts = []
    for path in sorted(SKILLS_DIR.glob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        lines = text.split("\n")
        if not lines:
            continue
        title = _extract_title(lines[0])
        desc = _extract_description(lines)
        rel = path.relative_to(DATA_DIR)
        parts.append(f"- **{title}**: {desc} (read with: read_file {rel})")
    return "\n".join(parts) if parts else ""
