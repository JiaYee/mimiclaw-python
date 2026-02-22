"""LLM proxy for Anthropic and OpenAI (replaces llm/llm_proxy.c)."""

import json
import logging
from dataclasses import dataclass, field

import httpx

from mimiclaw.config import (
    API_KEY,
    ANTHROPIC_API_URL,
    LLM_MAX_TOKENS,
    MAX_TOOL_CALLS,
    MODEL,
    MODEL_PROVIDER,
    OPENAI_API_URL,
    proxy_url,
)

logger = logging.getLogger(__name__)

ANTHROPIC_VERSION = "2023-06-01"


@dataclass
class LLMToolCall:
    """Single tool call from LLM response."""

    id: str
    name: str
    input: str


@dataclass
class LLMResponse:
    """Structured LLM response."""

    text: str = ""
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    tool_use: bool = False


def _is_openai() -> bool:
    return MODEL_PROVIDER == "openai"


def _convert_tools_openai(tools_json: str | None) -> list[dict] | None:
    """Convert Anthropic-style tools to OpenAI format."""
    if not tools_json:
        return None
    arr = json.loads(tools_json)
    if not isinstance(arr, list):
        return None
    out = []
    for t in arr:
        name = t.get("name")
        if not name:
            continue
        func = {"name": name}
        if "description" in t:
            func["description"] = t["description"]
        if "input_schema" in t:
            func["parameters"] = t["input_schema"]
        out.append({"type": "function", "function": func})
    return out if out else None


def _convert_messages_openai(system_prompt: str, messages: list[dict]) -> list[dict]:
    """Convert Anthropic-style messages to OpenAI format."""
    out = []
    if system_prompt:
        out.append({"role": "system", "content": system_prompt})

    for msg in messages:
        role = msg.get("role")
        content = msg.get("content")
        if not role:
            continue

        if isinstance(content, str):
            out.append({"role": role, "content": content})
            continue

        if not isinstance(content, list):
            continue

        if role == "assistant":
            text_parts = []
            tool_calls = []
            for block in content:
                btype = block.get("type")
                if btype == "text":
                    text_parts.append(block.get("text", ""))
                elif btype == "tool_use":
                    tc = {
                        "id": block.get("id", ""),
                        "type": "function",
                        "function": {
                            "name": block.get("name", ""),
                            "arguments": json.dumps(block.get("input", {}))
                            if isinstance(block.get("input"), dict)
                            else block.get("input", "{}"),
                        },
                    }
                    tool_calls.append(tc)
            m = {"role": "assistant", "content": "".join(text_parts) or ""}
            if tool_calls:
                m["tool_calls"] = tool_calls
            out.append(m)

        elif role == "user":
            for block in content:
                btype = block.get("type")
                if btype == "tool_result":
                    out.append(
                        {
                            "role": "tool",
                            "tool_call_id": block.get("tool_use_id", ""),
                            "content": block.get("content", ""),
                        }
                    )
                elif btype == "text":
                    out.append({"role": "user", "content": block.get("text", "")})

    return out


async def chat_tools(
    system_prompt: str,
    messages: list[dict],
    tools_json: str | None,
) -> LLMResponse:
    """
    Send chat completion request with tools. Non-streaming.
    Returns LLMResponse with text, tool_calls, and tool_use flag.
    """
    if not API_KEY:
        raise RuntimeError("No API key configured. Set MIMI_API_KEY in .env")

    proxy = proxy_url()
    timeout = httpx.Timeout(120.0)

    if _is_openai():
        body = {
            "model": MODEL,
            "max_completion_tokens": LLM_MAX_TOKENS,
            "messages": _convert_messages_openai(system_prompt, messages),
        }
        if tools_json:
            tools = _convert_tools_openai(tools_json)
            if tools:
                body["tools"] = tools
                body["tool_choice"] = "auto"
        url = OPENAI_API_URL
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        }
    else:
        body = {
            "model": MODEL,
            "max_tokens": LLM_MAX_TOKENS,
            "system": system_prompt,
            "messages": messages,
        }
        if tools_json:
            body["tools"] = json.loads(tools_json)
        url = ANTHROPIC_API_URL
        headers = {
            "Content-Type": "application/json",
            "x-api-key": API_KEY,
            "anthropic-version": ANTHROPIC_VERSION,
        }

    post_data = json.dumps(body, separators=(",", ":"))
    logger.info(
        "Calling LLM API (provider=%s, model=%s, body=%d bytes)",
        MODEL_PROVIDER,
        MODEL,
        len(post_data),
    )

    async with httpx.AsyncClient(proxy=proxy, timeout=timeout) as client:
        resp = await client.post(url, content=post_data, headers=headers)

    if resp.status_code != 200:
        logger.error("API error %d: %.500s", resp.status_code, resp.text)
        raise RuntimeError(f"LLM API error {resp.status_code}: {resp.text[:500]}")

    data = resp.json()

    if _is_openai():
        return _parse_openai_response(data)
    return _parse_anthropic_response(data)


def _parse_openai_response(data: dict) -> LLMResponse:
    """Parse OpenAI Chat Completions response."""
    result = LLMResponse()
    choices = data.get("choices", [])
    if not choices:
        return result

    choice = choices[0]
    result.tool_use = choice.get("finish_reason") == "tool_calls"

    message = choice.get("message", {})
    content = message.get("content")
    if content:
        result.text = content

    tool_calls = message.get("tool_calls", [])
    for tc in tool_calls[:MAX_TOOL_CALLS]:
        func = tc.get("function", {})
        args = func.get("arguments", "{}")
        if isinstance(args, dict):
            args = json.dumps(args)
        result.tool_calls.append(
            LLMToolCall(
                id=tc.get("id", ""),
                name=func.get("name", ""),
                input=args,
            )
        )
    if result.tool_calls:
        result.tool_use = True

    return result


def _parse_anthropic_response(data: dict) -> LLMResponse:
    """Parse Anthropic Messages API response."""
    result = LLMResponse()
    result.tool_use = data.get("stop_reason") == "tool_use"

    content = data.get("content", [])
    if not isinstance(content, list):
        return result

    text_parts = []
    for block in content:
        btype = block.get("type")
        if btype == "text":
            text_parts.append(block.get("text", ""))
        elif btype == "tool_use" and len(result.tool_calls) < MAX_TOOL_CALLS:
            inp = block.get("input")
            inp_str = json.dumps(inp) if isinstance(inp, dict) else (inp or "{}")
            result.tool_calls.append(
                LLMToolCall(
                    id=block.get("id", ""),
                    name=block.get("name", ""),
                    input=inp_str,
                )
            )
    result.text = "".join(text_parts)
    if result.tool_calls:
        result.tool_use = True

    return result


def init() -> None:
    """Initialize LLM proxy (no-op in Python, config from .env)."""
    if API_KEY:
        logger.info("LLM proxy initialized (provider=%s, model=%s)", MODEL_PROVIDER, MODEL)
    else:
        logger.warning("No API key. Set MIMI_API_KEY in .env")
