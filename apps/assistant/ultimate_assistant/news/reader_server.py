"""Lightweight, responsive Web Reader & REST API for the AI News Vault.
Accessible across your Tailscale mesh from desktop, laptop, or mobile.
Zero extra dependencies (uses Python standard library http.server + sqlite3).
"""
from __future__ import annotations

import html
import json
import logging
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from .crawler import crawl_all
from .briefing import synthesize_story_briefing
from .newspaper import build_newspaper_edition
from .store import NewsStore
from .triage import triage_news_items

LOG = logging.getLogger(__name__)


def build_reader_html() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Herald Intelligence — AI News & Research Archive</title>
  <style>
    :root {
      --bg: #0d1117;
      --card-bg: #161b22;
      --card-hover: #1f242c;
      --border: #30363d;
      --text: #e6edf3;
      --muted: #8b949e;
      --accent: #58a6ff;
      --accent-soft: rgba(88, 166, 255, 0.15);
      --badge-bg: #21262d;
      --font-serif: "Georgia", Cambria, "Times New Roman", serif;
      --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-sans);
      line-height: 1.5;
      padding-bottom: 60px;
    }
    header {
      background: #161b22;
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 100;
      padding: 16px 24px;
    }
    .header-content {
      max-width: 1200px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
    }
    .logo-group {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .logo-title {
      font-family: var(--font-serif);
      font-size: 1.5rem;
      font-weight: 700;
      letter-spacing: -0.5px;
      color: #fff;
    }
    .search-bar {
      flex: 1;
      max-width: 500px;
      position: relative;
    }
    .search-input {
      width: 100%;
      background: #0d1117;
      border: 1px solid var(--border);
      color: #fff;
      padding: 10px 16px 10px 38px;
      border-radius: 8px;
      font-size: 0.95rem;
      outline: none;
      transition: border-color 0.2s, box-shadow 0.2s;
    }
    .search-input:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(88, 166, 255, 0.2);
    }
    .search-icon {
      position: absolute;
      left: 12px;
      top: 50%;
      transform: translateY(-50%);
      color: var(--muted);
      font-size: 0.9rem;
    }
    .container {
      max-width: 1200px;
      margin: 24px auto;
      padding: 0 20px;
    }
    .filters {
      display: flex;
      gap: 8px;
      overflow-x: auto;
      padding-bottom: 12px;
      margin-bottom: 20px;
    }
    .filter-btn {
      background: var(--card-bg);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 6px 14px;
      border-radius: 20px;
      font-size: 0.85rem;
      cursor: pointer;
      white-space: nowrap;
      transition: all 0.15s;
    }
    .filter-btn:hover, .filter-btn.active {
      background: var(--accent);
      color: #0d1117;
      border-color: var(--accent);
      font-weight: 600;
    }
    .feed-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
      gap: 20px;
    }
    .article-card {
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 20px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      transition: transform 0.15s, border-color 0.15s, background-color 0.15s;
    }
    .article-card:hover {
      border-color: #58a6ff;
      background-color: var(--card-hover);
      transform: translateY(-2px);
    }
    .card-meta {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 10px;
      font-size: 0.8rem;
      color: var(--muted);
    }
    .badge {
      background: var(--badge-bg);
      color: var(--accent);
      border: 1px solid var(--border);
      padding: 2px 8px;
      border-radius: 12px;
      font-weight: 500;
      text-transform: uppercase;
      font-size: 0.7rem;
    }
    .article-title {
      font-size: 1.15rem;
      font-weight: 600;
      margin-bottom: 8px;
      line-height: 1.4;
    }
    .article-title a {
      color: #fff;
      text-decoration: none;
    }
    .article-title a:hover {
      color: var(--accent);
      text-decoration: underline;
    }
    .article-summary {
      color: #8b949e;
      font-size: 0.9rem;
      margin-bottom: 16px;
      flex-grow: 1;
      display: -webkit-box;
      -webkit-line-clamp: 4;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }
    .card-footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.8rem;
      color: var(--muted);
      border-top: 1px solid #21262d;
      padding-top: 12px;
    }
    .read-link {
      color: var(--accent);
      text-decoration: none;
      font-weight: 500;
      display: flex;
      align-items: center;
      gap: 4px;
    }
    .read-link:hover { text-decoration: underline; }
    .status-bar {
      font-size: 0.85rem;
      color: var(--muted);
      margin-bottom: 16px;
    }
    @media (max-width: 768px) {
      .header-content { flex-direction: column; align-items: stretch; }
      .search-bar { max-width: 100%; }
      .feed-grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <div class="header-content">
      <div class="logo-group">
        <span style="font-size: 1.6rem;">🗞️</span>
        <div>
          <div class="logo-title">Herald Intelligence</div>
          <div style="font-size: 0.75rem; color: var(--muted);">AI News & Research Archive</div>
        </div>
      </div>
      <div class="search-bar">
        <span class="search-icon">🔍</span>
        <input type="text" id="searchInput" class="search-input" placeholder="Search 2,500+ articles, papers, models..." oninput="handleSearch()">
      </div>
    </div>
  </header>

  <div class="container">
    <div class="filters">
      <button class="filter-btn active" onclick="setFilter('all', this)">All Feeds</button>
      <button class="filter-btn" onclick="setFilter('primary', this)">🏛️ Frontier Labs</button>
      <button class="filter-btn" onclick="setFilter('research', this)">🔬 Papers & Weights</button>
      <button class="filter-btn" onclick="setFilter('Anthropic', this)">Anthropic</button>
      <button class="filter-btn" onclick="setFilter('OpenAI', this)">OpenAI</button>
      <button class="filter-btn" onclick="setFilter('DeepMind', this)">Google DeepMind</button>
      <button class="filter-btn" onclick="setFilter('Hugging Face', this)">Hugging Face</button>
      <button class="filter-btn" onclick="setFilter('journalism', this)">📰 Tech Media</button>
    </div>

    <div class="status-bar" id="statusBar">Loading archive...</div>
    <div class="feed-grid" id="articleGrid"></div>
  </div>

  <script>
    let currentFilter = 'all';
    let searchTimeout = null;

    async function fetchArticles(query = '', filter = 'all') {
      const statusEl = document.getElementById('statusBar');
      statusEl.textContent = 'Searching archive...';
      try {
        const params = new URLSearchParams();
        if (query) params.set('q', query);
        if (filter !== 'all') params.set('filter', filter);
        const res = await fetch('/api/search?' + params.toString());
        const data = await res.json();
        renderArticles(data.items, data.total);
      } catch (err) {
        statusEl.textContent = 'Error loading articles: ' + err.message;
      }
    }

    function renderArticles(items, total) {
      const grid = document.getElementById('articleGrid');
      const statusEl = document.getElementById('statusBar');
      statusEl.textContent = `Displaying ${items.length} of ${total} indexed items`;

      if (!items || items.length === 0) {
        grid.innerHTML = '<div style="grid-column: 1/-1; text-align: center; padding: 60px 20px; color: var(--muted); font-size: 1.1rem;">No matching articles found in archive.</div>';
        return;
      }

      grid.innerHTML = items.map(it => {
        const dateStr = new Date(it.published_at).toLocaleDateString(undefined, {
          month: 'short', day: 'numeric', year: 'numeric'
        });
        const badgeText = (it.entities && it.entities[0]) || it.source_id.toUpperCase();
        return `
          <div class="article-card">
            <div>
              <div class="card-meta">
                <span class="badge">${escapeHtml(badgeText)}</span>
                <span>${dateStr}</span>
              </div>
              <h3 class="article-title">
                <a href="${escapeHtml(safeLink(it.url))}" target="_blank" rel="noopener noreferrer">${escapeHtml(it.title)}</a>
              </h3>
              <p class="article-summary">${escapeHtml(it.summary || 'No summary excerpt available.')}</p>
            </div>
            <div class="card-footer">
              <span>Source: <strong>${escapeHtml(it.source_id)}</strong></span>
              <a href="${escapeHtml(safeLink(it.url))}" target="_blank" rel="noopener noreferrer" class="read-link">Read &rarr;</a>
            </div>
          </div>
        `;
      }).join('');
    }

    function handleSearch() {
      clearTimeout(searchTimeout);
      searchTimeout = setTimeout(() => {
        const query = document.getElementById('searchInput').value.trim();
        fetchArticles(query, currentFilter);
      }, 200);
    }

    function setFilter(filterName, btn) {
      currentFilter = filterName;
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const query = document.getElementById('searchInput').value.trim();
      fetchArticles(query, currentFilter);
    }

    function escapeHtml(str) {
      if (!str) return '';
      return String(str).replace(/[&<>"']/g, function(m) {
        return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;'}[m];
      });
    }

    function safeLink(value) {
      try {
        const url = new URL(value);
        return ['http:', 'https:'].includes(url.protocol) ? url.href : '#';
      } catch { return '#'; }
    }

    // Initial load
    fetchArticles();
  </script>
</body>
</html>"""


class NewsRequestHandler(BaseHTTPRequestHandler):
    @property
    def store(self):
        return self.server.news_store

    def do_HEAD(self) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        query = parse_qs(parsed.query)

        # 1. Main HTML Interface
        if path == "" or path == "/index.html":
            content = build_reader_html().encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        # 2. Daily Newspaper View (HTML)
        if path == "/newspaper" or path == "/newspaper.html":
            edition = self.store.get_latest_edition()
            if not edition:
                edition = build_newspaper_edition(self.store)
            html_text = edition.get("html_content", "No edition available.")
            content = html_text.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        # 3. REST API: Search & Filter
        if path == "/api/search":
            q = (query.get("q") or [""])[0].strip()
            filter_val = (query.get("filter") or ["all"])[0].strip()
            limit = min(int((query.get("limit") or [60])[0]), 200)

            if q:
                items = self.store.search_items(q, limit=limit)
            else:
                items = self.store.get_recent_items(limit=limit)

            # Apply in-memory category / entity filter if requested
            if filter_val != "all":
                filtered = []
                for it in items:
                    tier = it.get("tier", "")
                    ents = it.get("entities", [])
                    src = it.get("source_id", "")
                    if filter_val in (tier, src) or filter_val in ents:
                        filtered.append(it)
                items = filtered

            response_data = {
                "query": q,
                "filter": filter_val,
                "total": len(items),
                "items": items,
            }
            body = json.dumps(response_data).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        # 4. REST API: Editions
        if path == "/api/edition":
            edition = self.store.get_latest_edition()
            if not edition:
                edition = build_newspaper_edition(self.store)
            body = json.dumps(edition).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        # 5. REST API: Deep Briefing
        if path == "/api/briefing":
            item_id = (query.get("id") or [""])[0].strip()
            item = None
            if item_id:
                with self.store._conn() as conn:
                    row = conn.execute("SELECT * FROM news_items WHERE id = ?", (item_id,)).fetchone()
                    if row:
                        d = dict(row)
                        d["categories"] = json.loads(d.get("categories_json") or "[]")
                        d["entities"] = json.loads(d.get("entities_json") or "[]")
                        d["metadata"] = json.loads(d.get("metadata_json") or "{}")
                        item = d

            if not item:
                self.send_error(HTTPStatus.NOT_FOUND, "Item not found")
                return

            briefing = synthesize_story_briefing(item)
            body = json.dumps(briefing).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        if self.headers.get('X-Ultimate-Assistant-News') != '1':
            self.send_error(HTTPStatus.FORBIDDEN, 'Explicit news API request header required')
            return
        origin = self.headers.get('Origin')
        if origin and urlparse(origin).netloc != self.headers.get('Host'):
            self.send_error(HTTPStatus.FORBIDDEN, 'Cross-origin updates are not allowed')
            return
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        # Trigger crawl & triage endpoint
        if path == "/api/crawl":
            stats = crawl_all(self.store)
            triage_news_items(self.store)
            body = json.dumps(stats).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def log_message(self, format: str, *args) -> None:
        # Quiet standard HTTP access logs
        return


def run_server(host: str = "127.0.0.1", port: int = 8795, *, store=None) -> None:
    server = ThreadingHTTPServer((host, port), NewsRequestHandler)
    server.news_store = store if store is not None else NewsStore()
    print(f"🗞️ Herald Intelligence Web Reader active on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
