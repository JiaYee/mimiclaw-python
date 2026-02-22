"""Web search via Brave Search API (replaces tools/tool_web_search.c)."""

import logging
import httpx

from mimiclaw.config import SEARCH_KEY, proxy_url

logger = logging.getLogger(__name__)

SEARCH_RESULT_COUNT = 5
SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"


def execute(input_json: str) -> str:
    """Execute web search. Input: {"query": "..."}. Returns formatted results."""
    import json

    try:
        data = json.loads(input_json)
        query = data.get("query")
        if not query:
            return "Error: missing 'query' field"
    except json.JSONDecodeError:
        return "Error: invalid JSON input"

    if not SEARCH_KEY:
        return "Error: Brave Search API key not configured. Set MIMI_SEARCH_KEY in .env."

    params = {"q": query, "count": SEARCH_RESULT_COUNT}
    headers = {"Accept": "application/json", "X-Subscription-Token": SEARCH_KEY}
    proxy = proxy_url()

    try:
        with httpx.Client(proxy=proxy, timeout=15.0) as client:
            resp = client.get(SEARCH_URL, params=params, headers=headers)
    except Exception as e:
        logger.exception("Search request failed")
        return f"Error: Search request failed: {e}"

    if resp.status_code != 200:
        return f"Error: Search API returned {resp.status_code}"

    try:
        root = resp.json()
    except Exception:
        return "Error: Failed to parse search results"

    web = root.get("web", {})
    results = web.get("results", [])
    if not results:
        return "No web results found."

    parts = []
    for i, item in enumerate(results[:SEARCH_RESULT_COUNT]):
        title = item.get("title", "")
        url = item.get("url", "")
        desc = item.get("description", "")
        parts.append(f"[{i + 1}] {title}\n{url}\n{desc}")

    output = "\n\n".join(parts)
    logger.info("Search complete, %d bytes result", len(output))
    return output
