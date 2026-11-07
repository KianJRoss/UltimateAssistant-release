"""MCP tools for AI News Intelligence & Historical Search.
Allows any agent in Ultimate Assistant to query the local SQLite FTS5 news archive.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional
from mcp.server.fastmcp import FastMCP

from .newspaper import build_newspaper_edition
from .store import NewsStore

mcp = FastMCP("ultimate-assistant-news")


@mcp.tool()
def search_ai_news(query: str, limit: int = 8) -> str:
    """Search the locally collected AI news and research archive across OpenAI, Anthropic,
    DeepMind, Hugging Face, arXiv, Ars Technica, The Verge, and TechCrunch.
    Executes lightning-fast SQLite FTS5 full-text search.
    """
    store = NewsStore()
    results = store.search_items(query, limit=limit)
    if not results:
        return f"No news or research items found matching '{query}'."

    lines = [f"Found {len(results)} items matching '{query}':\n"]
    for i, it in enumerate(results, 1):
        ents = f" [{', '.join(it.get('entities', []))}]" if it.get("entities") else ""
        lines.append(f"{i}. **{it['title']}** ({it['source_id']}){ents}")
        lines.append(f"   Published: {it['published_at'][:10]} · Link: {it['url']}")
        if it.get("summary"):
            lines.append(f"   Summary: {it['summary'][:180]}...")
        lines.append("")
    return "\n".join(lines)


@mcp.tool()
def get_ai_daily_dispatch() -> str:
    """Get the latest synthesized AI Daily Dispatch / Digital Newspaper summary."""
    store = NewsStore()
    edition = store.get_latest_edition()
    if not edition:
        edition = build_newspaper_edition(store)
    return edition.get("markdown_content", "No edition available.")


if __name__ == "__main__":
    mcp.run(transport="stdio")
