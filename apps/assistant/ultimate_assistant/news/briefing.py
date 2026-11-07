"""Present source excerpts without inventing findings or claimed implications."""
from __future__ import annotations

def synthesize_story_briefing(item: dict) -> dict:
    title = str(item.get("title") or "Untitled item").strip()
    source = str(item.get("source_id") or "Source").replace("_", " ").title()
    summary = str(item.get("summary") or "").strip()
    paragraphs = [p.strip() for p in summary.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = ["No source excerpt was supplied. Open the original item for details."]
    return {
        "id": item.get("id"), "title": title, "source": source,
        "date": str(item.get("published_at") or "")[:10],
        "url": str(item.get("url") or ""),
        "tags": list(item.get("entities") or []) + [str(c).replace("_", " ").title() for c in (item.get("categories") or [])[:2]],
        "takeaway": summary.split("\n", 1)[0] if summary else "Source details are not available in this feed.",
        "paragraphs": paragraphs,
        "impact": "Source excerpt; findings and implications have not been independently verified.",
    }
