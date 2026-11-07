"""Digital Newspaper synthesis engine for Ultimate Assistant.
Clusters multi-source coverage and formats structured daily editions (Markdown & HTML).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import json

from .store import NewsStore, utc_now_iso


def cluster_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group items by shared primary entity or topic similarity to avoid duplicate stories."""
    # For now, sort by score descending and deduplicate nearly identical titles
    sorted_items = sorted(items, key=lambda x: x.get("score", 0.0), reverse=True)
    seen_titles: List[str] = []
    clustered: List[Dict[str, Any]] = []

    for item in sorted_items:
        title_lower = item["title"].lower()
        # Simple word token similarity to avoid exact repeats
        words = set(w for w in title_lower.split() if len(w) > 3)
        duplicate = False
        for seen in seen_titles:
            seen_words = set(w for w in seen.split() if len(w) > 3)
            intersection = words & seen_words
            if len(intersection) >= 4 and len(intersection) / max(len(words), len(seen_words)) > 0.6:
                duplicate = True
                break

        if not duplicate:
            clustered.append(item)
            seen_titles.append(title_lower)

    return clustered


def build_newspaper_edition(
    store: NewsStore,
    edition_title: Optional[str] = None,
    since_iso: Optional[str] = None,
    top_n: int = 25,
) -> Dict[str, Any]:
    items = store.get_recent_items(since_iso=since_iso, limit=150)
    if not items:
        return {"error": "No news items available to build edition"}

    clustered = cluster_items(items)[:top_n]
    if not clustered:
        return {"error": "No unique stories found"}

    now = datetime.now(timezone.utc)
    date_str = now.strftime("%A, %B %d, %Y")
    edition_id = now.strftime("edition_%Y%m%d_%H%M%S")
    title = edition_title or f"The AI Daily Dispatch — {date_str}"

    # Section buckets
    lead_story = clustered[0]
    frontier_stories: List[Dict[str, Any]] = []
    research_papers: List[Dict[str, Any]] = []
    ecosystem_stories: List[Dict[str, Any]] = []
    industry_stories: List[Dict[str, Any]] = []

    for item in clustered[1:]:
        cats = item.get("categories", [])
        tier = item.get("tier", "")
        if "research_paper" in cats or tier == "research" or item.get("source_id") == "huggingface_papers":
            research_papers.append(item)
        elif tier == "primary" or "model_release" in cats:
            frontier_stories.append(item)
        elif "open_weights" in cats or "reasoning_and_agents" in cats or tier == "ecosystem":
            ecosystem_stories.append(item)
        else:
            industry_stories.append(item)

    # 1. Build Markdown Content
    md_lines = [
        f"# {title}",
        f"*Published by Ultimate Assistant News Intelligence · {date_str}*",
        "",
        "---",
        "",
        "## 📰 LEAD STORY",
        f"### [{lead_story['title']}]({lead_story['url']})",
        f"**Source:** {lead_story['source_id']} · **Entities:** {', '.join(lead_story.get('entities', [])) or 'General AI'} · **Score:** {lead_story.get('score', 0.0)}",
        "",
        f"> {lead_story.get('summary', 'No summary provided.')[:450]}...",
        "",
        "[Read full story ↗](" + lead_story['url'] + ")",
        "",
        "---",
    ]

    if frontier_stories:
        md_lines.extend(["## 🏛️ FRONTIER LABS & MODEL RELEASES", ""])
        for s in frontier_stories[:6]:
            ents = f" ({', '.join(s.get('entities', []))})" if s.get('entities') else ""
            md_lines.append(f"* **[{s['title']}]({s['url']})**{ents} — *{s['source_id']}*")
            if s.get("summary"):
                md_lines.append(f"  {s['summary'][:200]}...")
            md_lines.append("")

    if research_papers:
        md_lines.extend(["## 🔬 RESEARCH PAPERS & OPEN WEIGHTS", ""])
        for s in research_papers[:6]:
            upvotes = f" · 🔥 {s['metadata']['upvotes']} comments" if s.get("metadata", {}).get("upvotes") else ""
            md_lines.append(f"* **[{s['title']}]({s['url']})** — *{s.get('author') or s['source_id']}*{upvotes}")
            if s.get("summary"):
                md_lines.append(f"  {s['summary'][:220]}...")
            md_lines.append("")

    if ecosystem_stories:
        md_lines.extend(["## ⚡ TOOLING, AGENTS & LOCAL AI", ""])
        for s in ecosystem_stories[:5]:
            md_lines.append(f"* **[{s['title']}]({s['url']})** — *{s['source_id']}*")
            if s.get("summary"):
                md_lines.append(f"  {s['summary'][:180]}...")
            md_lines.append("")

    if industry_stories:
        md_lines.extend(["## 🌐 INDUSTRY, POLICY & COMPUTE", ""])
        for s in industry_stories[:5]:
            md_lines.append(f"* **[{s['title']}]({s['url']})** — *{s['source_id']}*")
            md_lines.append("")

    markdown_text = "\n".join(md_lines)

    # 2. Build Modern Newspaper HTML
    html_template = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{title}</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", serif;
      background: #0f1115;
      color: #e6e8ec;
      margin: 0;
      padding: 24px;
      line-height: 1.6;
    }}
    .newspaper-container {{
      max-width: 1000px;
      margin: 0 auto;
      background: #181b20;
      border: 1px solid #2e333d;
      border-radius: 8px;
      padding: 36px;
      box-shadow: 0 10px 30px rgba(0,0,0,0.5);
    }}
    .header {{
      text-align: center;
      border-bottom: 3px double #3e4451;
      padding-bottom: 20px;
      margin-bottom: 30px;
    }}
    .header h1 {{
      font-family: Georgia, "Times New Roman", serif;
      font-size: 2.4rem;
      letter-spacing: -0.5px;
      margin: 0 0 8px 0;
      color: #ffffff;
    }}
    .date-bar {{
      font-size: 0.9rem;
      color: #9aa0a6;
      text-transform: uppercase;
      letter-spacing: 1.5px;
    }}
    .lead-story {{
      background: #20242c;
      border-left: 4px solid #60a5fa;
      padding: 20px;
      border-radius: 4px;
      margin-bottom: 36px;
    }}
    .lead-story h2 {{
      margin-top: 0;
      font-size: 1.6rem;
    }}
    .lead-story a {{
      color: #60a5fa;
      text-decoration: none;
    }}
    .lead-story a:hover {{
      text-decoration: underline;
    }}
    .columns {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 32px;
    }}
    .section-title {{
      font-family: Georgia, serif;
      font-size: 1.25rem;
      border-bottom: 2px solid #3b82f6;
      padding-bottom: 6px;
      margin-bottom: 16px;
      color: #93c5fd;
    }}
    .article-card {{
      margin-bottom: 20px;
      padding-bottom: 16px;
      border-bottom: 1px solid #282c34;
    }}
    .article-title {{
      font-size: 1.05rem;
      font-weight: 600;
      margin-bottom: 6px;
    }}
    .article-title a {{
      color: #e2e8f0;
      text-decoration: none;
    }}
    .article-title a:hover {{
      color: #60a5fa;
    }}
    .meta {{
      font-size: 0.8rem;
      color: #8b949e;
      margin-bottom: 8px;
    }}
    .badge {{
      background: #2d3748;
      color: #cbd5e1;
      padding: 2px 6px;
      border-radius: 4px;
      font-size: 0.75rem;
    }}
  </style>
</head>
<body>
  <div class="newspaper-container">
    <div class="header">
      <h1>{title}</h1>
      <div class="date-bar">Ultimate Assistant Digital Edition · {date_str}</div>
    </div>

    <div class="lead-story">
      <div class="meta"><span class="badge">Lead Story</span> {lead_story['source_id'].upper()}</div>
      <h2><a href="{lead_story['url']}" target="_blank">{lead_story['title']}</a></h2>
      <p>{lead_story.get('summary', '')[:450]}...</p>
      <a href="{lead_story['url']}" target="_blank">Read complete announcement &rarr;</a>
    </div>

    <div class="columns">
      <div>
        <div class="section-title">🏛️ Frontier Labs & Announcements</div>
        {"".join(f'''
        <div class="article-card">
          <div class="meta">{s['source_id']} · {" ".join(f'<span class="badge">{e}</span>' for e in s.get("entities", []))}</div>
          <div class="article-title"><a href="{s['url']}" target="_blank">{s['title']}</a></div>
          <div style="font-size:0.9rem; color:#94a3b8;">{s.get('summary', '')[:160]}...</div>
        </div>''' for s in frontier_stories[:5])}
      </div>

      <div>
        <div class="section-title">🔬 Papers & Open Weights</div>
        {"".join(f'''
        <div class="article-card">
          <div class="meta">{s.get('author') or s['source_id']}</div>
          <div class="article-title"><a href="{s['url']}" target="_blank">{s['title']}</a></div>
          <div style="font-size:0.9rem; color:#94a3b8;">{s.get('summary', '')[:160]}...</div>
        </div>''' for s in research_papers[:5])}
      </div>
    </div>
  </div>
</body>
</html>"""

    edition_data = {
        "edition_id": edition_id,
        "date": date_str,
        "title": title,
        "lead_story_id": lead_story["id"],
        "item_ids": [it["id"] for it in clustered],
        "markdown_content": markdown_text,
        "html_content": html_template,
        "created_at": utc_now_iso(),
    }

    store.save_edition(edition_data)
    return edition_data
