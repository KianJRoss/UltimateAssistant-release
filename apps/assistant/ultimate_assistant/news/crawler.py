"""Multi-source crawler for AI news and research.
Modeled after FlowFuse's news_crawler.py with polite rate limiting and robust date parsing.
"""
from __future__ import annotations

import html
import logging
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx

from .sources import AI_SOURCES
from .store import NewsStore, make_item_id, utc_now_iso

LOG = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 (UltimateAssistant AI News Ingest)",
    "Accept": "application/rss+xml, application/atom+xml, application/json, text/html;q=0.9",
}


class RateLimiter:
    """Minimal interval rate limiter, identical to FlowFuse's RateLimiter."""
    def __init__(self, interval_seconds: float = 1.0):
        self.interval = interval_seconds
        self._last_call = 0.0

    def wait(self) -> None:
        elapsed = time.monotonic() - self._last_call
        if elapsed < self.interval:
            time.sleep(self.interval - elapsed)
        self._last_call = time.monotonic()


_GLOBAL_LIMITER = RateLimiter(0.5)


def clean_html(text: Optional[str]) -> str:
    if not text:
        return ""
    # Strip script/style
    clean = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", "", text, flags=re.DOTALL | re.I)
    # Strip HTML tags
    clean = re.sub(r"<[^>]+>", " ", clean)
    # Unescape HTML entities (&amp;, &#x27;, etc.)
    clean = html.unescape(clean)
    # Normalize whitespace
    return re.sub(r"\s+", " ", clean).strip()


def parse_date_to_iso(date_str: Optional[str]) -> str:
    if not date_str:
        return utc_now_iso()
    try:
        # Standard RFC 822/2822 RSS pubDate
        dt = parsedate_to_datetime(date_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        pass
    try:
        # ISO format like Atom feeds: 2026-11-06T12:00:00Z or with offset
        # Replace trailing 'Z' if needed
        clean = date_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return utc_now_iso()


def parse_rss_feed(content: bytes, source_key: str, source_def: Dict[str, Any]) -> List[Dict[str, Any]]:
    root = ET.fromstring(content)
    items: List[Dict[str, Any]] = []

    # Check for RSS 2.0 items
    for item in root.findall(".//item"):
        title_el = item.find("title")
        link_el = item.find("link")
        guid_el = item.find("guid")
        desc_el = item.find("description")
        date_el = item.find("pubDate")
        author_el = item.find("author") or item.find("{http://purl.org/dc/elements/1.1/}creator")

        title = clean_html(title_el.text) if title_el is not None else ""
        link = (link_el.text or "").strip() if link_el is not None else ""
        guid = (guid_el.text or "").strip() if guid_el is not None else None
        summary = clean_html(desc_el.text) if desc_el is not None else ""
        date_str = date_el.text if date_el is not None else None
        author = author_el.text.strip() if author_el is not None and author_el.text else ""

        if not link and guid and (guid.startswith("http://") or guid.startswith("https://")):
            link = guid

        if not link or not title:
            continue

        items.append({
            "id": make_item_id(link, guid),
            "source_id": source_key,
            "url": link,
            "title": title,
            "summary": summary[:2000],
            "author": author,
            "published_at": parse_date_to_iso(date_str),
            "tier": source_def["tier"],
            "entity": source_def.get("default_entity"),
            "metadata": {"feed_type": "rss"},
        })
    return items


def parse_atom_feed(content: bytes, source_key: str, source_def: Dict[str, Any]) -> List[Dict[str, Any]]:
    root = ET.fromstring(content)
    items: List[Dict[str, Any]] = []

    # Tag search without strict namespace
    for entry in root.iter():
        if not entry.tag.endswith("entry"):
            continue

        title, link, guid, summary, date_str, author = "", "", "", "", "", ""
        for child in entry:
            tag = child.tag.split("}")[-1]
            if tag == "title":
                title = clean_html(child.text)
            elif tag == "link":
                # Atom links can be href attribute
                href = child.attrib.get("href", "")
                rel = child.attrib.get("rel", "alternate")
                if href and (rel == "alternate" or not link):
                    link = href
            elif tag == "id":
                guid = (child.text or "").strip()
            elif tag in ("summary", "content"):
                if not summary:
                    summary = clean_html(child.text)
            elif tag in ("published", "updated"):
                if not date_str:
                    date_str = child.text
            elif tag == "author":
                name_child = child.find("{http://www.w3.org/2005/Atom}name")
                if name_child is not None and name_child.text:
                    author = name_child.text.strip()

        if not link and guid and (guid.startswith("http://") or guid.startswith("https://")):
            link = guid

        if not link or not title:
            continue

        items.append({
            "id": make_item_id(link, guid),
            "source_id": source_key,
            "url": link,
            "title": title,
            "summary": summary[:2000],
            "author": author,
            "published_at": parse_date_to_iso(date_str),
            "tier": source_def["tier"],
            "entity": source_def.get("default_entity"),
            "metadata": {"feed_type": "atom"},
        })
    return items


def parse_hf_daily_papers(data: Any, source_key: str, source_def: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not isinstance(data, list):
        return []
    items: List[Dict[str, Any]] = []
    for entry in data[:30]:  # Top 30 papers
        paper = entry.get("paper", {})
        paper_id = paper.get("id")
        title = paper.get("title", "").strip()
        summary = paper.get("summary", "").strip()
        published_at = paper.get("publishedAt") or utc_now_iso()
        upvotes = entry.get("numComments", 0)

        if not paper_id or not title:
            continue

        url = f"https://huggingface.co/papers/{paper_id}"
        items.append({
            "id": make_item_id(url, paper_id),
            "source_id": source_key,
            "url": url,
            "title": f"[Paper] {title}",
            "summary": summary[:2000],
            "author": ", ".join(a.get("name", "") for a in paper.get("authors", [])[:3]),
            "published_at": parse_date_to_iso(published_at),
            "tier": source_def["tier"],
            "entity": "Hugging Face",
            "metadata": {"paper_id": paper_id, "upvotes": upvotes, "feed_type": "hf_papers_json"},
        })
    return items


def parse_anthropic_html(html_text: str, source_key: str, source_def: Dict[str, Any]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    # Anthropic news links pattern
    # Extract slugs like /news/2026-us-midterms, /news/claude-3-7-sonnet, etc.
    found_slugs = set(re.findall(r'href="(/news/[a-zA-Z0-9_-]+)"', html_text))
    base_url = "https://www.anthropic.com"

    for path in sorted(list(found_slugs)):
        if path in ("/news", "/news/"):
            continue
        slug = path.split("/")[-1]
        # Clean title from slug
        title = slug.replace("-", " ").title()
        url = urljoin(base_url, path)
        items.append({
            "id": make_item_id(url),
            "source_id": source_key,
            "url": url,
            "title": f"[Anthropic Announcement] {title}",
            "summary": f"Official news release from Anthropic: {title}.",
            "author": "Anthropic",
            "published_at": utc_now_iso(),
            "tier": source_def["tier"],
            "entity": "Anthropic",
            "metadata": {"slug": slug, "feed_type": "anthropic_html"},
        })
    return items


def crawl_source(source_key: str, source_def: Dict[str, Any], client: Optional[httpx.Client] = None) -> List[Dict[str, Any]]:
    _GLOBAL_LIMITER.wait()
    close_client = False
    if client is None:
        client = httpx.Client(headers=DEFAULT_HEADERS, timeout=12, follow_redirects=True)
        close_client = True

    url = source_def["url"]
    feed_type = source_def.get("type", "rss")

    try:
        response = client.get(url)
        if response.status_code != 200:
            LOG.warning(f"Failed to fetch {source_key} ({url}): HTTP {response.status_code}")
            return []

        if feed_type == "hf_papers_json":
            return parse_hf_daily_papers(response.json(), source_key, source_def)
        elif feed_type == "anthropic_html":
            return parse_anthropic_html(response.text, source_key, source_def)
        elif feed_type == "atom":
            return parse_atom_feed(response.content, source_key, source_def)
        else:
            # Default to RSS with fallback to Atom
            try:
                items = parse_rss_feed(response.content, source_key, source_def)
                if not items:
                    items = parse_atom_feed(response.content, source_key, source_def)
                return items
            except ET.ParseError:
                LOG.error(f"XML parse error on {source_key}")
                return []
    except Exception as e:
        LOG.error(f"Error crawling {source_key}: {e}")
        return []
    finally:
        if close_client:
            client.close()


def crawl_all(store: NewsStore, sources: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    sources = sources or AI_SOURCES
    stats = {"sources_polled": 0, "total_items": 0, "new_items": 0, "errors": []}

    with httpx.Client(headers=DEFAULT_HEADERS, timeout=15, follow_redirects=True) as client:
        for key, sdef in sources.items():
            stats["sources_polled"] += 1
            try:
                items = crawl_source(key, sdef, client=client)
                stats["total_items"] += len(items)
                for item in items:
                    if store.insert_item(item):
                        stats["new_items"] += 1
            except Exception as e:
                stats["errors"].append({"source": key, "error": str(e)})

    return stats
