"""AI News Intelligence and Digital Newspaper package for Ultimate Assistant.
Modeled after FlowFuse's point-in-time crawler and triage architectures.
"""
from __future__ import annotations

from .crawler import crawl_all, crawl_source
from .newspaper import build_newspaper_edition
from .sources import AI_SOURCES
from .store import NewsStore
from .triage import triage_news_items

__all__ = [
    "AI_SOURCES",
    "NewsStore",
    "crawl_all",
    "crawl_source",
    "triage_news_items",
    "build_newspaper_edition",
]
