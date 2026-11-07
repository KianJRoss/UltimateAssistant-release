"""Point-in-time SQLite storage for news items and generated newspaper editions.
Follows the FlowFuse storage contract: preserve real publication dates and point-in-time evidence.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_item_id(url: str, guid: Optional[str] = None) -> str:
    raw = (guid.strip() if guid and guid.strip() else url.strip()).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:32]


class NewsStore:
    def __init__(self, db_path: Optional[str | Path] = None):
        if db_path is None:
            # Default to Ultimate Assistant state / runtime path
            from ..settings import settings
            base_dir = settings.user_data_dir / "news"
            legacy = Path.home() / ".ultimate_assistant" / "news" / "ai_news_vault.sqlite"
            if legacy.is_file() and not (base_dir / "ai_news_vault.sqlite").exists():
                # Keep an existing archive in place; another process may own it.
                base_dir = legacy.parent
            base_dir.mkdir(parents=True, exist_ok=True)
            self.db_path = base_dir / "ai_news_vault.sqlite"
        else:
            self.db_path = Path(db_path)
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._init_tables()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_tables(self) -> None:
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS news_items (
                    id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL,
                    url TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    summary TEXT,
                    author TEXT,
                    published_at TEXT NOT NULL,
                    crawled_at TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    entity TEXT,
                    categories_json TEXT DEFAULT '[]',
                    entities_json TEXT DEFAULT '[]',
                    score REAL DEFAULT 0.0,
                    metadata_json TEXT DEFAULT '{}'
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_news_published
                ON news_items (published_at DESC)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_news_source
                ON news_items (source_id, published_at DESC)
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS newspaper_editions (
                    edition_id TEXT PRIMARY KEY,
                    date TEXT NOT NULL,
                    title TEXT NOT NULL,
                    lead_story_id TEXT,
                    item_ids_json TEXT NOT NULL,
                    markdown_content TEXT NOT NULL,
                    html_content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS news_fts USING fts5(
                    title,
                    summary,
                    content='news_items',
                    content_rowid='rowid'
                )
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS news_ai AFTER INSERT ON news_items BEGIN
                    INSERT INTO news_fts(rowid, title, summary)
                    VALUES (new.rowid, new.title, new.summary);
                END
            """)

    def insert_item(self, item: Dict[str, Any]) -> bool:
        """Insert a single news item if not already present. Returns True if newly inserted."""
        item_id = item.get("id") or make_item_id(item["url"], item.get("guid"))
        with self._conn() as conn:
            cur = conn.execute("""
                INSERT OR IGNORE INTO news_items (
                    id, source_id, url, title, summary, author, published_at,
                    crawled_at, tier, entity, categories_json, entities_json, score, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item_id,
                item["source_id"],
                item["url"],
                item["title"],
                item.get("summary", ""),
                item.get("author", ""),
                item["published_at"],
                item.get("crawled_at", utc_now_iso()),
                item.get("tier", "general"),
                item.get("entity"),
                json.dumps(item.get("categories", [])),
                json.dumps(item.get("entities", [])),
                float(item.get("score", 0.0)),
                json.dumps(item.get("metadata", {})),
            ))
            return cur.rowcount > 0

    def update_triage(self, item_id: str, categories: List[str], entities: List[str], score: float) -> None:
        """Update triage classifications and score for an existing item."""
        with self._conn() as conn:
            conn.execute("""
                UPDATE news_items
                SET categories_json = ?, entities_json = ?, score = ?
                WHERE id = ?
            """, (
                json.dumps(categories),
                json.dumps(entities),
                score,
                item_id,
            ))

    def get_recent_items(self, since_iso: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        query = "SELECT * FROM news_items"
        params: List[Any] = []
        if since_iso:
            query += " WHERE published_at >= ?"
            params.append(since_iso)
        query += " ORDER BY published_at DESC LIMIT ?"
        params.append(limit)

        with self._conn() as conn:
            rows = conn.execute(query, params).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["categories"] = json.loads(d.get("categories_json") or "[]")
                d["entities"] = json.loads(d.get("entities_json") or "[]")
                d["metadata"] = json.loads(d.get("metadata_json") or "{}")
                out.append(d)
            return out

    def search_items(self, query_text: str, limit: int = 25) -> List[Dict[str, Any]]:
        """Fast full-text search across titles and summaries using SQLite FTS5."""
        clean_q = query_text.replace("'", " ").replace('"', ' ').strip()
        if not clean_q:
            return self.get_recent_items(limit=limit)

        # In FTS5, wrap terms in quotes to prevent hyphen and syntax errors
        tokens = [f'"{t}"' for t in clean_q.split() if t]
        fts_query = " AND ".join(tokens)

        with self._conn() as conn:
            # Query FTS index joined with news_items
            rows = conn.execute("""
                SELECT n.*
                FROM news_items n
                JOIN news_fts f ON f.rowid = n.rowid
                WHERE news_fts MATCH ?
                ORDER BY rank, n.published_at DESC
                LIMIT ?
            """, (fts_query, limit)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["categories"] = json.loads(d.get("categories_json") or "[]")
                d["entities"] = json.loads(d.get("entities_json") or "[]")
                d["metadata"] = json.loads(d.get("metadata_json") or "{}")
                out.append(d)
            return out

    def get_untriaged_items(self, limit: int = 200) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("""
                SELECT * FROM news_items
                WHERE categories_json = '[]' OR categories_json IS NULL
                ORDER BY published_at DESC LIMIT ?
            """, (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["categories"] = json.loads(d.get("categories_json") or "[]")
                d["entities"] = json.loads(d.get("entities_json") or "[]")
                d["metadata"] = json.loads(d.get("metadata_json") or "{}")
                out.append(d)
            return out

    def save_edition(self, edition: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO newspaper_editions (
                    edition_id, date, title, lead_story_id, item_ids_json,
                    markdown_content, html_content, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                edition["edition_id"],
                edition["date"],
                edition["title"],
                edition.get("lead_story_id"),
                json.dumps(edition.get("item_ids", [])),
                edition["markdown_content"],
                edition["html_content"],
                edition.get("created_at", utc_now_iso()),
            ))

    def get_latest_edition(self) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("""
                SELECT * FROM newspaper_editions
                ORDER BY created_at DESC LIMIT 1
            """).fetchone()
            if not row:
                return None
            d = dict(row)
            d["item_ids"] = json.loads(d.get("item_ids_json") or "[]")
            return d
