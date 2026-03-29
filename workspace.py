"""
Workspace cache — fetches live project/task names from Notion and caches them.
Injected into the LLM prompt so it knows your exact project names and state.
Auto-refreshes every CACHE_TTL seconds. Run with --refresh to force update.
"""
import json
import time
from pathlib import Path
import requests

from config import NOTION_TOKEN, DATABASES, CACHE_DIR, CACHE_TTL

_CACHE_FILE = Path(CACHE_DIR) / "workspace.json"
_BASE = "https://api.notion.com/v1"
_HEADERS = {
    "Authorization":  f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type":   "application/json",
}


def _query(database_id: str, body: dict | None = None) -> list:
    results = []
    payload = {"page_size": 100, **(body or {})}
    while True:
        r = requests.post(
            f"{_BASE}/databases/{database_id}/query",
            headers=_HEADERS,
            json=payload,
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        results.extend(data.get("results", []))
        if not data.get("has_more"):
            break
        payload["start_cursor"] = data["next_cursor"]
    return results


def _title(props: dict, key: str) -> str:
    prop = props.get(key, {})
    parts = prop.get("title", [])
    return "".join(p.get("plain_text", "") for p in parts).strip()


def _select(props: dict, key: str) -> str | None:
    prop = props.get(key, {})
    s = prop.get("select")
    return s["name"] if s else None


def _status_val(props: dict, key: str) -> str | None:
    prop = props.get(key, {})
    s = prop.get("status")
    return s["name"] if s else None


def _date_val(props: dict, key: str) -> str | None:
    prop = props.get(key, {})
    d = prop.get("date")
    return d["start"] if d else None


def _fetch_snapshot() -> dict:
    # Projects
    projects = []
    for page in _query(DATABASES["projects"]):
        props = page["properties"]
        name = _title(props, "Project")
        if name:
            projects.append({
                "name":     name,
                "id":       page["id"],
                "url":      page["url"],
                "status":   _select(props, "Status"),
                "priority": _select(props, "Priority"),
                "domain":   _select(props, "Domain"),
            })
    # Sort by priority then name
    _porder = {"P0 · Now": 0, "P1 · Next": 1, "P2 · Later": 2, "P3 · Backlog": 3}
    projects.sort(key=lambda p: (_porder.get(p.get("priority") or "", 9), p["name"]))

    # Open tasks
    tasks = []
    try:
        pages = _query(DATABASES["tasks"], {
            "filter": {"property": "Status", "status": {"does_not_equal": "Done"}}
        })
        for page in pages:
            props = page["properties"]
            name = _title(props, "Task")
            if name:
                tasks.append({
                    "name":   name,
                    "id":     page["id"],
                    "url":    page["url"],
                    "status": _status_val(props, "Status"),
                    "due":    _date_val(props, "Due"),
                })
    except Exception:
        pass

    snapshot = {
        "_updated_at": time.time(),
        "projects": projects,
        "tasks":    tasks,
    }
    Path(CACHE_DIR).mkdir(exist_ok=True)
    _CACHE_FILE.write_text(json.dumps(snapshot, indent=2))
    return snapshot


def load(force: bool = False) -> dict:
    """Load workspace snapshot; auto-refreshes if stale. force=True always fetches."""
    if not force and _CACHE_FILE.exists():
        try:
            snapshot = json.loads(_CACHE_FILE.read_text())
            age = time.time() - snapshot.get("_updated_at", 0)
            if age < CACHE_TTL:
                return snapshot
        except (json.JSONDecodeError, KeyError):
            pass
    return _fetch_snapshot()


def format_for_prompt(snapshot: dict) -> str:
    """Return a compact workspace summary for injection into the LLM prompt."""
    lines = []

    projects = snapshot.get("projects", [])
    if projects:
        lines.append("YOUR PROJECTS (use these exact names):")
        for p in projects:
            st = p.get("status") or "—"
            pr = p.get("priority") or "—"
            lines.append(f"  • {p['name']}  [{st} | {pr}]")

    tasks = snapshot.get("tasks", [])
    if tasks:
        lines.append("")
        lines.append("YOUR OPEN TASKS:")
        for t in tasks[:20]:
            st  = t.get("status") or "—"
            due = f"  due:{t['due']}" if t.get("due") else ""
            lines.append(f"  • {t['name']}  [{st}{due}]")

    return "\n".join(lines)
