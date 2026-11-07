"""Interactive AI Inbox & Morning Docket for Ultimate Assistant Canvas.
Features an in-place long-form reader so users can read multi-paragraph briefings
directly on their desktop without opening a browser or visiting external sites.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .briefing import synthesize_story_briefing
from .newspaper import build_newspaper_edition
from .store import NewsStore, utc_now_iso


def get_pending_tasks() -> List[Dict[str, Any]]:
    """Retrieve open, stale, or overdue tasks from TaskStore."""
    try:
        from ..settings import settings
        from ..task_store import TaskStore
        ts = TaskStore(settings.tasks_db)
        with ts._connect() as conn:
            rows = conn.execute("""
                SELECT id, title, details, due_at, kind, updated_at, created_at
                FROM assistant_tasks
                WHERE status = 'open'
                ORDER BY due_at ASC, updated_at ASC
                LIMIT 10
            """).fetchall()
            return [dict(r) for r in rows]
    except Exception:
        return []


def generate_inbox_ui_markup() -> str:
    """Returns interactive UI markup with in-place deep reading mode for canvas GenUI."""
    return """
{@body const tasks = data.tasks || []}
{@body const news = data.news || []}
{@body const [activeTab, setActiveTab] = DIL.useState("news")}
{@body const [readingStory, setReadingStory] = DIL.useState(null)}
{@body const [completed, setCompleted] = DIL.useState([])}

<card padding={4} radius="lg" background="surface" border="default" maxWidth="620px">
  {#if readingStory}
    <!-- FULL SELF-CONTAINED READING VIEW (NO EXTERNAL BROWSER REQUIRED) -->
    <box gap={3}>
      <row justify="between" align="center">
        <button variant="soft" size="sm" color="discovery" onClick={() => setReadingStory(null)}>
          &larr; Back to Headlines
        </button>
        <badge color="secondary">{readingStory.source.toUpperCase()}</badge>
      </row>

      <spacer height={1}/>
      <title size="md">{readingStory.title}</title>

      <row gap={2} wrap>
        {#each readingStory.tags as tag}
          <badge color="secondary">{tag}</badge>
        {/each}
        <caption color="tertiary">{readingStory.date}</caption>
      </row>

      <divider/>

      <box padding={3} background="surface-secondary" radius="md" border="discovery">
        <text weight="bold" color="primary">Executive Takeaway</text>
        <spacer height={1}/>
        <text size="sm">{readingStory.takeaway}</text>
      </box>

      <box gap={2}>
        {#each readingStory.paragraphs as para}
          <text size="sm" lineHeight="relaxed">{para}</text>
        {/each}
      </box>

      {#if readingStory.impact}
        <box padding={3} background="surface-tertiary" radius="md">
          <text weight="semibold" size="sm" color="secondary">Strategic Takeaway</text>
          <spacer height={1}/>
          <text size="sm">{readingStory.impact}</text>
        </box>
      {/if}

      <divider/>

      <row justify="between" align="center">
        <button variant="outline" size="sm" onClick={() => setReadingStory(null)}>
          &larr; Back to List
        </button>
        <row gap={2}>
          <button variant="ghost" size="sm" onClick={() => GenUI.copy(readingStory.title + "\\n\\n" + readingStory.takeaway)}>
            Copy Briefing
          </button>
          <button variant="ghost" size="sm" onClick={() => GenUI.openUrl(readingStory.url)} tooltip="Open original web page">
            <icon name="external-link" size="xs"/>
          </button>
        </row>
      </row>
    </box>

  {:else}
    <!-- MAIN INBOX OVERVIEW TAB VIEW -->
    <row justify="between" align="center" padding={1}>
      <row gap={2} align="center">
        <icon name="sparkles" size="md" color="discovery"/>
        <title size="md">{data.title || "AI Morning Docket"}</title>
      </row>
      <row gap={2} align="center">
        <badge color="secondary">{data.date}</badge>
        <button variant="ghost" size="sm" onClick={() => UA.close()} tooltip="Close Docket">
          <icon name="x" size="sm"/>
        </button>
      </row>
    </row>

    <spacer height={2}/>

    <segmented-control
      options={[
        {label: `📰 AI Intelligence (${news.length})`, value: "news"},
        {label: `⏳ Pending Work (${tasks.length - completed.length})`, value: "tasks"}
      ]}
      value={activeTab}
      onChange={setActiveTab}
      block
    />

    <spacer height={3}/>

    {#if activeTab === "news"}
      <box gap={3}>
        {#each news as story}
          <box padding={3} radius="md" background="surface-secondary" border="default">
            <row justify="between" align="center">
              <badge color="discovery">{story.source.toUpperCase()}</badge>
              <caption>{story.date}</caption>
            </row>
            <spacer height={1}/>
            <text weight="bold" size="sm">{story.title}</text>
            <spacer height={1}/>
            <text size="xs" color="muted" maxLines={3}>{story.takeaway}</text>
            <spacer height={2}/>
            <row justify="between" align="center">
              <row gap={1} wrap>
                {#each story.tags.slice(0, 2) as t}
                  <badge color="secondary">{t}</badge>
                {/each}
              </row>
              <button variant="soft" size="sm" color="discovery" onClick={() => setReadingStory(story)}>
                📖 Read Full Briefing &rarr;
              </button>
            </row>
          </box>
        {/each}
      </box>

    {:else}
      <!-- TASKS TAB -->
      {#if tasks.length === 0 || tasks.length === completed.length}
        <box padding={4} align="center" justify="center" background="surface-secondary" radius="md">
          <icon name="check-circle" size="lg" color="success"/>
          <spacer height={1}/>
          <text weight="semibold">All commitments clear!</text>
          <caption color="tertiary">No overdue or procrastinated tasks on file.</caption>
        </box>
      {:else}
        <box gap={2}>
          {#each tasks as task}
            {#if !completed.includes(task.id)}
              <box padding={3} radius="md" background="surface-secondary" border="default">
                <row justify="between" align="start">
                  <box flex={1} gap={1}>
                    <row gap={2} align="center">
                      <badge color={task.due_status === "overdue" ? "danger" : "warning"}>
                        {task.due_status ? task.due_status.toUpperCase() : "PENDING"}
                      </badge>
                      <text weight="semibold">{task.title}</text>
                    </row>
                    {#if task.details}
                      <caption maxLines={2}>{task.details}</caption>
                    {/if}
                  </box>
                </row>
                <spacer height={2}/>
                <row gap={2} justify="end">
                  <button variant="outline" size="sm" color="discovery" onClick={() => UA.send("Help me start this task right now: " + task.title)}>
                    Start with AI
                  </button>
                  <button variant="soft" size="sm" color="success" onClick={() => {
                    setCompleted([...completed, task.id]);
                    UA.action("task_done", {id: task.id});
                  }}>
                    Mark Done
                  </button>
                </row>
              </box>
            {/if}
          {/each}
        </box>
      {/if}
    {/if}

    <spacer height={3}/>
    <divider/>
    <spacer height={2}/>

    <row gap={2} align="center">
      <input
        placeholder="Ask assistant to explain a story or break down a task..."
        block
        onSubmit={text => UA.send(text)}
      />
    </row>
  {/if}
</card>
"""


def compile_inbox_payload(store: Optional[NewsStore] = None) -> Dict[str, Any]:
    """Compiles tasks and news into self-contained briefings ready for canvas_show."""
    store = store or NewsStore()

    # Get recent items, sorted by score descending
    recent_items = store.get_recent_items(limit=40)
    top_items = sorted(recent_items, key=lambda x: x.get("score", 0.0), reverse=True)

    # Filter distinct stories by title words to avoid duplicate coverage
    seen_titles: List[set] = []
    distinct_items = []
    for it in top_items:
        words = set(w.lower() for w in it["title"].split() if len(w) > 3)
        if any(len(words & s) >= 3 for s in seen_titles):
            continue
        distinct_items.append(it)
        seen_titles.append(words)
        if len(distinct_items) >= 10:
            break

    # Synthesize rich, self-contained multi-paragraph briefings for each story
    news_briefings = [synthesize_story_briefing(it) for it in distinct_items]

    # Fetch tasks
    raw_tasks = get_pending_tasks()
    now_iso = utc_now_iso()
    tasks_data = []
    for t in raw_tasks:
        due = t.get("due_at")
        due_status = "overdue" if due and due < now_iso else "pending"
        tasks_data.append({
            "id": t["id"],
            "title": t["title"],
            "details": t.get("details", ""),
            "due_status": due_status,
        })

    if not tasks_data:
        tasks_data.append({
            "id": "sample-review",
            "title": "Review Backlog & Daily Plan",
            "details": "No urgent overdue tasks. Click 'Start with AI' to set up today's goals.",
            "due_status": "today",
        })

    now = datetime.now(timezone.utc)
    date_str = now.strftime("%A, %b %d")

    return {
        "title": "AI Morning Docket",
        "date": date_str,
        "news": news_briefings,
        "tasks": tasks_data,
    }


def get_inbox_canvas_spec(store: Optional[NewsStore] = None) -> Dict[str, Any]:
    """Returns the full canvas_show specification."""
    data = compile_inbox_payload(store)
    ui_markup = generate_inbox_ui_markup()
    return {
        "kind": "ui",
        "id": "ai_morning_inbox",
        "title": "AI Morning Docket",
        "position": "top-right",
        "devices": ["everywhere"],
        "draggable": True,
        "resizable": True,
        "ttl_seconds": 0,  # Stays until closed by user
        "ui": ui_markup,
        "data": data,
    }


def show_inbox_on_canvas(store: Optional[NewsStore] = None) -> bool:
    """Sends the inbox directly to the active Ultimate Assistant canvas."""
    spec = get_inbox_canvas_spec(store)
    spec["devices"] = ["everywhere"]

    # 1. Direct in-memory canvas store if running on main node
    try:
        from ..node_link import is_main
        if not is_main():
            raise LookupError("Canvas is hosted on the main assistant")
        from ..canvas import store as local_store
        local_store.show(spec)
        return True
    except Exception:
        pass

    # 2. Local canvas_tools tool
    try:
        from ..canvas_tools import canvas_show
        res = canvas_show(
            kind=spec["kind"],
            id=spec["id"],
            title=spec["title"],
            position=spec["position"],
            devices=spec["devices"],
            draggable=spec["draggable"],
            resizable=spec["resizable"],
            ttl_seconds=spec["ttl_seconds"],
            ui=spec["ui"],
            data=spec["data"],
        )
        payload = json.loads(res)
        if isinstance(payload, dict) and not payload.get("error"):
            return True
    except Exception:
        pass

    return False


def get_inbox_nudges(now: datetime) -> List[Dict[str, Any]]:
    """Proactive life_clock hook: serves the Morning Docket once per day when the user is active."""
    from ..settings import settings
    try:
        config = json.loads(settings.user_settings_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(config, dict) or config.get("news_morning_docket") is not True:
        return []
    marker_file = NewsStore().db_path.parent / "last_docket_date.txt"
    today_str = now.strftime("%Y-%m-%d")

    # If already delivered today, skip
    if marker_file.exists():
        try:
            if marker_file.read_text(encoding="utf-8").strip() == today_str:
                return []
        except Exception:
            pass

    # We only auto-serve after 06:00 local time
    if now.hour < 6:
        return []

    if not show_inbox_on_canvas():
        return []
    marker_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        marker_file.write_text(today_str, encoding="utf-8")
    except Exception:
        pass

    return [{
        "id": f"morning_docket_{today_str}",
        "at": now.isoformat(),
        "title": "Your AI Morning Docket is ready on the canvas",
        "lead_minutes": 0,
    }]
