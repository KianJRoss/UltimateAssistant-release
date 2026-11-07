"""Curated source catalog for AI News intelligence.
Modeled after FlowFuse's MARKET_WIDE_SOURCES configuration.
"""
from __future__ import annotations

from typing import Any, Dict

# Tier classification:
# - primary: Frontier AI labs & foundation model creators (OpenAI, Anthropic, Google, etc.)
# - ecosystem: Hubs, weights, tooling, and developer infrastructure (Hugging Face, etc.)
# - research: Peer-reviewed and preprint repositories (arXiv, etc.)
# - journalism: Established technology news outlets covering industry moves
# - community: Developer and research discussions (Hacker News, etc.)

AI_SOURCES: Dict[str, Dict[str, Any]] = {
    # Tier 1: Frontier Primary Sources
    "openai": {
        "name": "OpenAI News",
        "url": "https://openai.com/news/rss.xml",
        "type": "rss",
        "tier": "primary",
        "default_entity": "OpenAI",
        "domain": "openai.com",
    },
    "deepmind": {
        "name": "Google DeepMind Blog",
        "url": "https://deepmind.google/blog/rss.xml",
        "type": "rss",
        "tier": "primary",
        "default_entity": "Google DeepMind",
        "domain": "deepmind.google",
    },
    "anthropic": {
        "name": "Anthropic News & Announcements",
        "url": "https://www.anthropic.com/news",
        "type": "anthropic_html",
        "tier": "primary",
        "default_entity": "Anthropic",
        "domain": "anthropic.com",
    },

    # Tier 2: Open Weights & Ecosystem
    "huggingface_blog": {
        "name": "Hugging Face Blog",
        "url": "https://huggingface.co/blog/feed.xml",
        "type": "rss",
        "tier": "ecosystem",
        "default_entity": "Hugging Face",
        "domain": "huggingface.co",
    },
    "huggingface_papers": {
        "name": "Hugging Face Daily Papers",
        "url": "https://huggingface.co/api/daily_papers",
        "type": "hf_papers_json",
        "tier": "ecosystem",
        "default_entity": "Hugging Face",
        "domain": "huggingface.co",
    },

    # Tier 3: Research Preprints
    "arxiv_ai": {
        "name": "arXiv cs.AI (Artificial Intelligence)",
        "url": "https://export.arxiv.org/rss/cs.AI",
        "type": "rss",
        "tier": "research",
        "default_entity": None,
        "domain": "arxiv.org",
    },

    # Tier 4: Technology Journalism
    "the_verge": {
        "name": "The Verge",
        "url": "https://www.theverge.com/rss/index.xml",
        "type": "atom",
        "tier": "journalism",
        "default_entity": None,
        "domain": "theverge.com",
    },
    "ars_technica": {
        "name": "Ars Technica",
        "url": "https://feeds.arstechnica.com/arstechnica/technology-lab",
        "type": "rss",
        "tier": "journalism",
        "default_entity": None,
        "domain": "arstechnica.com",
    },
    "techcrunch_ai": {
        "name": "TechCrunch AI",
        "url": "https://techcrunch.com/category/artificial-intelligence/feed/",
        "type": "rss",
        "tier": "journalism",
        "default_entity": None,
        "domain": "techcrunch.com",
    },
    "venturebeat_ai": {
        "name": "VentureBeat AI",
        "url": "https://venturebeat.com/category/ai/feed/",
        "type": "rss",
        "tier": "journalism",
        "default_entity": None,
        "domain": "venturebeat.com",
    },
    "mit_tech_review": {
        "name": "MIT Technology Review AI",
        "url": "https://www.technologyreview.com/topic/artificial-intelligence/feed/",
        "type": "rss",
        "tier": "journalism",
        "default_entity": None,
        "domain": "technologyreview.com",
    },

    # Tier 5: Developer Community
    "hackernews_ai": {
        "name": "Hacker News (AI Top)",
        "url": "https://hnrss.org/newest?q=AI+OR+LLM+OR+Anthropic+OR+OpenAI+OR+DeepMind&points=30",
        "type": "rss",
        "tier": "community",
        "default_entity": None,
        "domain": "news.ycombinator.com",
    },
}
