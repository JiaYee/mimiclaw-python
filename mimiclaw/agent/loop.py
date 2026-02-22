"""ReAct agent loop with tool calling (replaces agent/agent_loop.c)."""

import json
import logging
from typing import Any

from mimiclaw.agent.context import build_system_prompt
from mimiclaw.bus import MimiMsg, pop_inbound, push_outbound
from mimiclaw.config import (
    AGENT_MAX_HISTORY,
    AGENT_MAX_TOOL_ITER,
    AGENT_SEND_WORKING_STATUS,
    CHAN_SYSTEM,
)
from mimiclaw.llm.proxy import LLMToolCall, LLMResponse, chat_tools
from mimiclaw.memory.session import append as session_append, get_history_json
from mimiclaw.tools.registry import execute as tool_execute, get_tools_json

logger = logging.getLogger(__name__)


def _build_assistant_content(resp: LLMResponse) -> list[dict]:
    """Build assistant message content array (text + tool_use blocks)."""
    content: list[dict] = []
    if resp.text:
        content.append({"type": "text", "text": resp.text})
    for call in resp.tool_calls:
        inp = {}
        try:
            inp = json.loads(call.input) if call.input else {}
        except json.JSONDecodeError:
            pass
        content.append(
            {
                "type": "tool_use",
                "id": call.id,
                "name": call.name,
                "input": inp,
            }
        )
    return content


def _patch_cron_add_context(call: LLMToolCall, msg: MimiMsg) -> str | None:
    """Patch cron_add tool input with channel/chat_id from current turn."""
    if call.name != "cron_add":
        return None
    try:
        data = json.loads(call.input) if call.input else {}
    except json.JSONDecodeError:
        data = {}
    changed = False
    if not data.get("channel") and msg.channel:
        data["channel"] = msg.channel
        changed = True
    if msg.channel in ("terminal", "websocket") and msg.chat_id:
        cid = data.get("chat_id")
        if not cid or cid == "cron":
            data["chat_id"] = msg.chat_id
            changed = True
    if changed:
        logger.info("Patched cron_add target to %s:%s", msg.channel, msg.chat_id)
        return json.dumps(data, separators=(",", ":"))
    return None


def _build_tool_results(resp: LLMResponse, msg: MimiMsg) -> list[dict]:
    """Execute tools and build tool_result content array."""
    content: list[dict] = []
    for call in resp.tool_calls:
        tool_input = call.input or "{}"
        patched = _patch_cron_add_context(call, msg)
        if patched:
            tool_input = patched
        result = tool_execute(call.name, tool_input)
        logger.info("Tool %s result: %d bytes", call.name, len(result))
        content.append(
            {
                "type": "tool_result",
                "tool_use_id": call.id,
                "content": result,
            }
        )
    return content


async def _agent_loop_task() -> None:
    """Main agent loop: pop inbound, process, push outbound."""
    tools_json = get_tools_json()

    while True:
        msg = await pop_inbound(timeout=None)
        if msg is None:
            continue

        logger.info("Processing message from %s:%s", msg.channel, msg.chat_id)

        system_prompt = build_system_prompt(msg.channel, msg.chat_id)
        history = get_history_json(msg.chat_id, AGENT_MAX_HISTORY)
        messages: list[dict[str, Any]] = [
            {"role": m["role"], "content": m["content"]} for m in history
        ]
        messages.append({"role": "user", "content": msg.content})

        final_text: str | None = None
        iteration = 0
        sent_working = False

        while iteration < AGENT_MAX_TOOL_ITER:
            if (
                AGENT_SEND_WORKING_STATUS
                and not sent_working
                and msg.channel != CHAN_SYSTEM
            ):
                status = MimiMsg(
                    channel=msg.channel,
                    chat_id=msg.chat_id,
                    content="mimi is working...",
                )
                await push_outbound(status)
                sent_working = True

            try:
                resp = await chat_tools(system_prompt, messages, tools_json)
            except Exception as e:
                logger.exception("LLM call failed: %s", e)
                break

            if not resp.tool_use:
                if resp.text:
                    final_text = resp.text
                break

            logger.info("Tool use iteration %d: %d calls", iteration + 1, len(resp.tool_calls))

            messages.append(
                {
                    "role": "assistant",
                    "content": _build_assistant_content(resp),
                }
            )
            messages.append(
                {
                    "role": "user",
                    "content": _build_tool_results(resp, msg),
                }
            )
            iteration += 1

        if final_text and final_text.strip():
            session_append(msg.chat_id, "user", msg.content)
            session_append(msg.chat_id, "assistant", final_text)
            logger.info("Session saved for chat %s", msg.chat_id)
            out = MimiMsg(channel=msg.channel, chat_id=msg.chat_id, content=final_text)
            await push_outbound(out)
        else:
            out = MimiMsg(
                channel=msg.channel,
                chat_id=msg.chat_id,
                content="Sorry, I encountered an error.",
            )
            await push_outbound(out)


def init() -> None:
    """Initialize agent loop (no-op)."""
    logger.info("Agent loop initialized")


async def start() -> None:
    """Start agent loop as background task."""
    import asyncio

    asyncio.create_task(_agent_loop_task())
    logger.info("Agent loop started")
