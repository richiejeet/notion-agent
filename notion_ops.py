"""
All Notion API operations for LifeHQ — uses the Notion REST API directly via requests.
Covers all 16 databases: Projects, Tasks, Daily Log, Study Sessions, Issues, Ideas,
Engagements, Gym Sessions, Gym Exercises, Swimming, Identity Log, Archetypes,
Food Planner, Topics, Problem Practice, Investments.
"""
import difflib
from datetime import date as _date, timedelta
import requests

from config import NOTION_TOKEN, DATABASES

_BASE = "https://api.notion.com/v1"
_HEADERS = {
    "Authorization":  f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type":   "application/json",
}


def _get(path: str, **params) -> dict:
    r = requests.get(f"{_BASE}{path}", headers=_HEADERS, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def _post(path: str, body: dict) -> dict:
    r = requests.post(f"{_BASE}{path}", headers=_HEADERS, json=body, timeout=30)
    r.raise_for_status()
    return r.json()


def _patch(path: str, body: dict) -> dict:
    r = requests.patch(f"{_BASE}{path}", headers=_HEADERS, json=body, timeout=30)
    r.raise_for_status()
    return r.json()


def _query_db(database_id: str, body: dict | None = None, page_size: int = 100) -> list:
    """Query a database and collect all results, handling pagination."""
    results = []
    payload = {"page_size": page_size, **(body or {})}
    while True:
        resp = _post(f"/databases/{database_id}/query", payload)
        results.extend(resp.get("results", []))
        if not resp.get("has_more"):
            break
        payload["start_cursor"] = resp["next_cursor"]
    return results


# ── Property type maps ─────────────────────────────────────────────────────────

PROJECTS_SCHEMA: dict[str, str] = {
    "Project":                 "title",
    "Status":                  "select",
    "Priority":                "select",
    "Domain":                  "select",
    "Tier":                    "select",
    "Notes":                   "rich_text",
    "One-liner":               "rich_text",
    "Outcome (Ship criteria)": "rich_text",
    "Outcome (Ship cadence)":  "rich_text",
    "Repo/Link":               "url",
    "Last Updated":            "date",
    "Ethics flags":            "multi_select",
}

TASKS_SCHEMA: dict[str, str] = {
    "Task":          "title",
    "Status":        "status",
    "Priority":      "select",
    "Area":          "multi_select",
    "Time Estimate": "select",
    "Due":           "date",
    "Notes":         "rich_text",
}

DAILY_LOG_SCHEMA: dict[str, str] = {
    "Name":               "title",
    "Date":               "date",
    "Day Type":           "select",
    "Energy (1\u20135)":  "number",  # en-dash
    "Sleep Hours":        "number",
    "Areas Touched":      "multi_select",
    "Main Intent":        "rich_text",
    "Mood Snapshot":      "select",
    "Big 3 Done?":        "checkbox",
    "Logged-out Time":    "date",
}

STUDY_SESSIONS_SCHEMA: dict[str, str] = {
    "Session Title":   "title",
    "Date":            "date",
    "Session Type":    "select",
    "Depth Level":     "select",
    "Duration":        "number",
    "Output Produced": "select",
    "Reflection":      "rich_text",
}

ISSUES_SCHEMA: dict[str, str] = {
    "Issue":             "title",
    "Status":            "select",
    "Severity":          "select",
    "Type":              "select",
    "Notes":             "rich_text",
    "Date Reported":     "date",
    "Target Resolution": "date",
}

IDEAS_SCHEMA: dict[str, str] = {
    "Idea":           "title",
    "Area":           "select",
    "Potential Tier": "select",
    "Score":          "number",
    "Notes":          "rich_text",
    "Linked Project": "rich_text",
    "Captured":       "date",
}

ENGAGEMENTS_SCHEMA: dict[str, str] = {
    "Engagement Name":  "title",
    "Status":           "status",
    "Engagement Type":  "select",
    "Domain":           "select",
    "Strategic Value":  "select",
    "Client / Student": "rich_text",
    "Notes":            "rich_text",
    "Next Milestone":   "rich_text",
    "Output Produced":  "rich_text",
    "Rate":             "number",
    "Hours per Week":   "number",
    "Total Revenue":    "number",
    "Start Date":       "date",
    "End Date":         "date",
}

GYM_SESSIONS_SCHEMA: dict[str, str] = {
    "Session":          "title",
    "Focus":            "select",
    "Duration (mins)":  "number",
    "Energy Level":     "select",
    "Perceived Effort": "select",
    "Personal Record":  "checkbox",
    "Notes":            "rich_text",
    "Date":             "date",
}

GYM_EXERCISES_SCHEMA: dict[str, str] = {
    "Exercise":       "title",
    "Muscle":         "select",
    "Equipment":      "select",
    "Difficulty":     "select",
    "Sets":           "number",
    "Reps":           "number",
    "Last Weight":    "number",
    "Starting Weight":"number",
    "Personal Record":"number",
    "PR Date":        "date",
    "Notes":          "rich_text",
}

SWIMMING_SCHEMA: dict[str, str] = {
    "Session":                   "title",
    "Total Distance (meters)":   "number",
    "Freestyle Distance (meters)":  "number",
    "Backstroke Distance (meters)": "number",
    "Breaststroke Distance (meters)":"number",
    "Longest Continuous (m)":    "number",
    "Time (mins)":               "number",
    "Focus Type":                "multi_select",
    "Energy Level":              "select",
    "Perceived Effort":          "select",
    "Breathing Difficulty":      "select",
    "Fast day":                  "checkbox",
    "Notes":                     "rich_text",
    "Date":                      "date",
}

IDENTITY_LOG_SCHEMA: dict[str, str] = {
    "Entry":           "title",
    "Dominant State":  "select",
    "Trigger":         "rich_text",
    "Response":        "rich_text",
    "Lesson":          "rich_text",
    "Energy Level":    "number",
    "Alignment Score": "number",
    "Date":            "date",
}

ARCHETYPES_SCHEMA: dict[str, str] = {
    "Archetype Name":      "title",
    "Status":              "status",
    "Description":         "rich_text",
    "Strengths":           "rich_text",
    "Risks":               "rich_text",
    "Activation Triggers": "rich_text",
    "Control Strategies":  "rich_text",
    "Last Observed":       "date",
}

FOOD_PLANNER_SCHEMA: dict[str, str] = {
    "Meal Name":            "title",
    "Meal Type":            "select",
    "Category":             "select",
    "Calories":             "number",
    "Effort Level":         "select",
    "Typical Time":         "select",
    "Fast Day Compatible":  "checkbox",
    "Protein Priority":     "checkbox",
    "Go-To Meal":           "checkbox",
    "MyFitnessPal Entry":   "url",
    "Notes":                "rich_text",
    "Last Made":            "date",
}

TOPICS_SCHEMA: dict[str, str] = {
    "Topic":         "title",
    "Layer":         "select",
    "Subdomain":     "select",
    "Status":        "status",
    "Mastery Level": "select",
    "Priority":      "select",
    "Resources":     "url",
    "Notes":         "rich_text",
}

PROBLEM_PRACTICE_SCHEMA: dict[str, str] = {
    "Problem Name":  "title",
    "Difficulty":    "select",
    "Source":        "select",
    "Solved?":       "select",
    "Mistake Type":  "select",
    "Time Taken":    "number",
    "Solution Notes":"rich_text",
    "Revisit Date":  "date",
}

INVESTMENTS_SCHEMA: dict[str, str] = {
    # Fetched live — will be populated on first use via self_patch or manually
}


# ── Low-level property helpers ─────────────────────────────────────────────────

def _fmt(prop_type: str, value) -> dict | None:
    if prop_type == "title":
        return {"title": [{"text": {"content": str(value)}}]}
    if prop_type == "select":
        return {"select": {"name": str(value)}}
    if prop_type == "status":
        return {"status": {"name": str(value)}}
    if prop_type == "multi_select":
        items = value if isinstance(value, list) else [value]
        return {"multi_select": [{"name": str(v)} for v in items]}
    if prop_type == "rich_text":
        return {"rich_text": [{"text": {"content": str(value)}}]}
    if prop_type == "number":
        try:
            return {"number": float(value)}
        except (TypeError, ValueError):
            return None
    if prop_type == "checkbox":
        if isinstance(value, str):
            value = value.lower() in ("true", "yes", "1", "done")
        return {"checkbox": bool(value)}
    if prop_type == "url":
        return {"url": str(value)}
    if prop_type == "date":
        return {"date": {"start": str(value)}}
    return None


def _read(prop: dict):
    if not prop:
        return None
    t = prop.get("type")
    if t == "title":
        return "".join(p.get("plain_text", "") for p in prop.get("title", []))
    if t == "select":
        s = prop.get("select")
        return s["name"] if s else None
    if t == "status":
        s = prop.get("status")
        return s["name"] if s else None
    if t == "multi_select":
        return [o["name"] for o in prop.get("multi_select", [])]
    if t == "rich_text":
        return "".join(p.get("plain_text", "") for p in prop.get("rich_text", []))
    if t == "number":
        return prop.get("number")
    if t == "checkbox":
        return prop.get("checkbox")
    if t == "url":
        return prop.get("url")
    if t == "date":
        d = prop.get("date")
        return d["start"] if d else None
    if t == "rollup":
        r = prop.get("rollup", {})
        if r.get("type") == "date":
            d = r.get("date")
            return d["start"] if d else None
        if r.get("type") == "number":
            return r.get("number")
        if r.get("type") == "array":
            return [_read(p) for p in r.get("array", []) if _read(p) is not None]
    return None


def _flatten(page: dict) -> dict:
    result: dict = {"_id": page["id"], "_url": page["url"]}
    for name, prop in page.get("properties", {}).items():
        val = _read(prop)
        if val not in (None, "", []):
            result[name] = val
    return result


def _build_props(schema: dict, fields: dict) -> tuple[dict, list[str]]:
    props: dict = {}
    skipped: list[str] = []
    for field, value in fields.items():
        prop_type = schema.get(field)
        if not prop_type:
            skipped.append(field)
            continue
        formatted = _fmt(prop_type, value)
        if formatted is not None:
            props[field] = formatted
    return props, skipped


def _fuzzy_find(name: str, candidates: dict[str, dict]) -> dict | None:
    query = name.lower().replace("_", " ").strip()
    if query in candidates:
        return candidates[query]
    matches = difflib.get_close_matches(query, candidates.keys(), n=1, cutoff=0.35)
    if matches:
        return candidates[matches[0]]
    for key, item in candidates.items():
        if query in key or key in query:
            return item
    return None


def _build_filter(schema: dict, filters: dict, base_conditions: list | None = None) -> dict:
    """
    Build a Notion API filter body from a schema + filter dict.
    Supports select, status, multi_select, title/rich_text, number, checkbox, date.
    For date: value can be a string (equals) or dict ({"on_or_after": ..., "on_or_before": ...}).
    For number: value can be a number (equals) or dict ({"greater_than_or_equal_to": 4}).
    For checkbox: value can be bool or string "true"/"false".
    """
    conditions = list(base_conditions or [])
    for prop, value in filters.items():
        pt = schema.get(prop)
        if not pt:
            continue
        if pt == "status":
            conditions.append({"property": prop, "status": {"equals": value}})
        elif pt == "select":
            conditions.append({"property": prop, "select": {"equals": value}})
        elif pt == "multi_select":
            conditions.append({"property": prop, "multi_select": {"contains": value}})
        elif pt in ("title", "rich_text"):
            conditions.append({"property": prop, "rich_text": {"contains": value}})
        elif pt == "number":
            if isinstance(value, dict):
                for op, val in value.items():
                    conditions.append({"property": prop, "number": {op: float(val)}})
            else:
                conditions.append({"property": prop, "number": {"equals": float(value)}})
        elif pt == "checkbox":
            if isinstance(value, str):
                value = value.lower() in ("true", "yes", "1")
            conditions.append({"property": prop, "checkbox": {"equals": bool(value)}})
        elif pt == "date":
            if isinstance(value, dict):
                for op, val in value.items():
                    conditions.append({"property": prop, "date": {op: val}})
            else:
                conditions.append({"property": prop, "date": {"equals": value}})
    body: dict = {}
    if len(conditions) == 1:
        body["filter"] = conditions[0]
    elif len(conditions) > 1:
        body["filter"] = {"and": conditions}
    return body


def _generic_list(db_key: str, schema: dict, filters: dict | None = None,
                  sort_prop: str = "Date", sort_dir: str = "descending",
                  limit: int = 10, base_conditions: list | None = None) -> list[dict]:
    """Shared list/query function for any database."""
    body = _build_filter(schema, filters or {}, base_conditions)
    body["sorts"] = [{"property": sort_prop, "direction": sort_dir}]
    body["page_size"] = limit
    return [_flatten(p) for p in _query_db(DATABASES[db_key], body, page_size=limit)]


def _generic_update(schema: dict, page_id: str, updates: dict) -> dict:
    """Shared update function for any database."""
    props, skipped = _build_props(schema, updates)
    if not props:
        return {"error": f"No valid fields. Skipped: {skipped}"}
    result = _patch(f"/pages/{page_id}", {"properties": props})
    return {"updated": list(props.keys()), "skipped": skipped, "page_id": result["id"]}


def _generic_create(db_key: str, schema: dict, fields: dict,
                    title_field: str, auto_date: bool = True) -> dict:
    """Shared create/log function for any database."""
    props, skipped = _build_props(schema, fields)
    if title_field not in props:
        return {"error": f"'{title_field}' is required."}
    if auto_date and "Date" in schema and "Date" not in props:
        props["Date"] = _fmt("date", _date.today().isoformat())
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES[db_key]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def _generic_find(db_key: str, schema: dict, name: str, title_field: str) -> dict | None:
    """Find an entry by fuzzy-matching the title field."""
    entries = _generic_list(db_key, schema, limit=100)
    candidates = {e.get(title_field, "").lower(): e for e in entries if e.get(title_field)}
    return _fuzzy_find(name, candidates)


# ── Projects ───────────────────────────────────────────────────────────────────

def list_projects(filters: dict | None = None) -> list[dict]:
    body: dict = {}
    if filters:
        conditions = []
        for prop, value in filters.items():
            pt = PROJECTS_SCHEMA.get(prop, "select")
            if pt == "select":
                conditions.append({"property": prop, "select": {"equals": value}})
            elif pt == "multi_select":
                conditions.append({"property": prop, "multi_select": {"contains": value}})
            elif pt in ("title", "rich_text"):
                conditions.append({"property": prop, "rich_text": {"contains": value}})
        body["filter"] = conditions[0] if len(conditions) == 1 else {"and": conditions}
    return [_flatten(p) for p in _query_db(DATABASES["projects"], body)]


def find_project(name: str) -> dict | None:
    projects = list_projects()
    candidates = {
        p.get("Project", "").lower().replace("_", " "): p
        for p in projects if p.get("Project")
    }
    return _fuzzy_find(name, candidates)


def update_project(page_id: str, updates: dict) -> dict:
    aliased, skipped_aliases = {}, []
    for k, v in updates.items():
        if k.lower() in ("deadline", "due", "due date"):
            skipped_aliases.append(f"{k!r} → use 'Last Updated' (Deadline is a rollup)")
        else:
            aliased[k] = v
    props, skipped = _build_props(PROJECTS_SCHEMA, aliased)
    skipped.extend(skipped_aliases)
    if not props:
        return {"error": f"No valid fields. Skipped: {skipped}"}
    result = _patch(f"/pages/{page_id}", {"properties": props})
    return {"updated": list(props.keys()), "skipped": skipped, "page_id": result["id"]}


def create_project(fields: dict) -> dict:
    props, skipped = _build_props(PROJECTS_SCHEMA, fields)
    if "Project" not in props:
        return {"error": "'Project' (name) is required."}
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["projects"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


# ── Tasks ──────────────────────────────────────────────────────────────────────

def list_tasks(filters: dict | None = None, include_done: bool = False) -> list[dict]:
    conditions = []
    if not include_done:
        conditions.append({"property": "Status", "status": {"does_not_equal": "Done"}})
    if filters:
        for prop, value in filters.items():
            pt = TASKS_SCHEMA.get(prop, "select")
            if pt == "status":
                conditions.append({"property": prop, "status": {"equals": value}})
            elif pt == "select":
                conditions.append({"property": prop, "select": {"equals": value}})
            elif pt == "multi_select":
                conditions.append({"property": prop, "multi_select": {"contains": value}})
            elif pt == "date":
                if isinstance(value, dict):
                    for op, val in value.items():
                        conditions.append({"property": prop, "date": {op: val}})
                else:
                    conditions.append({"property": prop, "date": {"equals": value}})
    body: dict = {}
    if len(conditions) == 1:
        body["filter"] = conditions[0]
    elif len(conditions) > 1:
        body["filter"] = {"and": conditions}
    body["sorts"] = [{"property": "Due", "direction": "ascending"}]
    return [_flatten(p) for p in _query_db(DATABASES["tasks"], body)]


def find_task(name: str) -> dict | None:
    tasks = list_tasks(include_done=False)
    candidates = {t.get("Task", "").lower(): t for t in tasks if t.get("Task")}
    return _fuzzy_find(name, candidates)


def create_task(fields: dict) -> dict:
    props, skipped = _build_props(TASKS_SCHEMA, fields)
    if "Task" not in props:
        return {"error": "'Task' name is required."}
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["tasks"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def update_task(page_id: str, updates: dict) -> dict:
    props, skipped = _build_props(TASKS_SCHEMA, updates)
    if not props:
        return {"error": f"No valid fields. Skipped: {skipped}"}
    result = _patch(f"/pages/{page_id}", {"properties": props})
    return {"updated": list(props.keys()), "skipped": skipped, "page_id": result["id"]}


def complete_task(page_id: str) -> dict:
    result = _patch(f"/pages/{page_id}", {
        "properties": {"Status": {"status": {"name": "Done"}}}
    })
    return {"done": result["id"]}


# ── Daily Log ──────────────────────────────────────────────────────────────────

def add_daily_log(fields: dict) -> dict:
    props, skipped = _build_props(DAILY_LOG_SCHEMA, fields)
    today = _date.today().isoformat()
    if "Name" not in props:
        props["Name"] = _fmt("title", today)
    if "Date" not in props:
        props["Date"] = _fmt("date", today)
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["daily_log"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def get_today_log() -> dict | None:
    today = _date.today().isoformat()
    results = _query_db(DATABASES["daily_log"], {
        "filter": {"property": "Date", "date": {"equals": today}},
        "page_size": 1,
    }, page_size=1)
    return _flatten(results[0]) if results else None


def get_yesterday_log() -> dict | None:
    yesterday = (_date.today() - timedelta(days=1)).isoformat()
    results = _query_db(DATABASES["daily_log"], {
        "filter": {"property": "Date", "date": {"equals": yesterday}},
        "page_size": 1,
    }, page_size=1)
    return _flatten(results[0]) if results else None


def update_daily_log(page_id: str, updates: dict) -> dict:
    props, skipped = _build_props(DAILY_LOG_SCHEMA, updates)
    if not props:
        return {"error": f"No valid fields. Skipped: {skipped}"}
    result = _patch(f"/pages/{page_id}", {"properties": props})
    return {"updated": list(props.keys()), "skipped": skipped}


def list_daily_logs(limit: int = 7, filters: dict | None = None) -> list[dict]:
    body = _build_filter(DAILY_LOG_SCHEMA, filters or {})
    body["sorts"] = [{"property": "Date", "direction": "descending"}]
    body["page_size"] = limit
    return [_flatten(p) for p in _query_db(DATABASES["daily_log"], body, page_size=limit)]


def list_daily_logs_range(start: str, end: str) -> list[dict]:
    """List daily logs between two dates (inclusive)."""
    body = {
        "filter": {"and": [
            {"property": "Date", "date": {"on_or_after": start}},
            {"property": "Date", "date": {"on_or_before": end}},
        ]},
        "sorts": [{"property": "Date", "direction": "descending"}],
    }
    return [_flatten(p) for p in _query_db(DATABASES["daily_log"], body)]


# ── Study Sessions ─────────────────────────────────────────────────────────────

def log_study_session(fields: dict) -> dict:
    props, skipped = _build_props(STUDY_SESSIONS_SCHEMA, fields)
    if "Session Title" not in props:
        props["Session Title"] = _fmt("title", f"Session {_date.today().isoformat()}")
    if "Date" not in props:
        props["Date"] = _fmt("date", _date.today().isoformat())
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["study_sessions"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def list_study_sessions(limit: int = 5, filters: dict | None = None) -> list[dict]:
    return _generic_list("study_sessions", STUDY_SESSIONS_SCHEMA,
                         filters=filters, limit=limit)


# ── Issues ─────────────────────────────────────────────────────────────────────

def log_issue(fields: dict) -> dict:
    props, skipped = _build_props(ISSUES_SCHEMA, fields)
    if "Issue" not in props:
        return {"error": "Issue title is required."}
    if "Date Reported" not in props:
        props["Date Reported"] = _fmt("date", _date.today().isoformat())
    if "Status" not in props:
        props["Status"] = _fmt("select", "Open")
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["issues"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def list_issues(open_only: bool = True, filters: dict | None = None) -> list[dict]:
    base = []
    if open_only and not (filters and "Status" in filters):
        base.append({"property": "Status", "select": {"equals": "Open"}})
    return _generic_list("issues", ISSUES_SCHEMA, filters=filters,
                         sort_prop="Severity", limit=50, base_conditions=base)


def find_issue(name: str) -> dict | None:
    return _generic_find("issues", ISSUES_SCHEMA, name, "Issue")


def update_issue(page_id: str, updates: dict) -> dict:
    return _generic_update(ISSUES_SCHEMA, page_id, updates)


# ── Ideas Inbox ────────────────────────────────────────────────────────────────

def add_idea(fields: dict) -> dict:
    props, skipped = _build_props(IDEAS_SCHEMA, fields)
    if "Idea" not in props:
        return {"error": "Idea title is required."}
    if "Captured" not in props:
        props["Captured"] = _fmt("date", _date.today().isoformat())
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["ideas"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def list_ideas(filters: dict | None = None, limit: int = 20) -> list[dict]:
    return _generic_list("ideas", IDEAS_SCHEMA, filters=filters,
                         sort_prop="Captured", limit=limit)


def find_idea(name: str) -> dict | None:
    return _generic_find("ideas", IDEAS_SCHEMA, name, "Idea")


def update_idea(page_id: str, updates: dict) -> dict:
    return _generic_update(IDEAS_SCHEMA, page_id, updates)


# ── Engagements ────────────────────────────────────────────────────────────────

def list_engagements(active_only: bool = True, filters: dict | None = None) -> list[dict]:
    base = []
    if active_only and not (filters and "Status" in filters):
        base.append({"property": "Status", "status": {"equals": "Active"}})
    return _generic_list("engagements", ENGAGEMENTS_SCHEMA, filters=filters,
                         sort_prop="Start Date", limit=50, base_conditions=base)


# ── Gym Sessions ───────────────────────────────────────────────────────────────

def log_gym_session(fields: dict) -> dict:
    return _generic_create("gym_sessions", GYM_SESSIONS_SCHEMA, fields, "Session")


def list_gym_sessions(filters: dict | None = None, limit: int = 10) -> list[dict]:
    return _generic_list("gym_sessions", GYM_SESSIONS_SCHEMA, filters=filters, limit=limit)


# ── Gym Exercises (read-only reference library) ───────────────────────────────

def list_gym_exercises(filters: dict | None = None, limit: int = 50) -> list[dict]:
    return _generic_list("gym_exercises", GYM_EXERCISES_SCHEMA, filters=filters,
                         sort_prop="Exercise", sort_dir="ascending", limit=limit)


# ── Swimming Sessions ─────────────────────────────────────────────────────────

def log_swimming(fields: dict) -> dict:
    return _generic_create("swimming", SWIMMING_SCHEMA, fields, "Session")


def list_swimming(filters: dict | None = None, limit: int = 10) -> list[dict]:
    return _generic_list("swimming", SWIMMING_SCHEMA, filters=filters, limit=limit)


# ── Identity Log ──────────────────────────────────────────────────────────────

def log_identity(fields: dict) -> dict:
    return _generic_create("identity_log", IDENTITY_LOG_SCHEMA, fields, "Entry")


def list_identity_log(filters: dict | None = None, limit: int = 10) -> list[dict]:
    return _generic_list("identity_log", IDENTITY_LOG_SCHEMA, filters=filters, limit=limit)


# ── Archetype Tracker ─────────────────────────────────────────────────────────

def create_archetype(fields: dict) -> dict:
    return _generic_create("archetypes", ARCHETYPES_SCHEMA, fields,
                           "Archetype Name", auto_date=False)


def list_archetypes(filters: dict | None = None, limit: int = 20) -> list[dict]:
    return _generic_list("archetypes", ARCHETYPES_SCHEMA, filters=filters,
                         sort_prop="Last Observed", limit=limit)


def find_archetype(name: str) -> dict | None:
    return _generic_find("archetypes", ARCHETYPES_SCHEMA, name, "Archetype Name")


def update_archetype(page_id: str, updates: dict) -> dict:
    return _generic_update(ARCHETYPES_SCHEMA, page_id, updates)


# ── Food Planner ──────────────────────────────────────────────────────────────

def log_meal(fields: dict) -> dict:
    return _generic_create("food_planner", FOOD_PLANNER_SCHEMA, fields,
                           "Meal Name", auto_date=False)


def list_meals(filters: dict | None = None, limit: int = 20) -> list[dict]:
    return _generic_list("food_planner", FOOD_PLANNER_SCHEMA, filters=filters,
                         sort_prop="Last Made", limit=limit)


def find_meal(name: str) -> dict | None:
    return _generic_find("food_planner", FOOD_PLANNER_SCHEMA, name, "Meal Name")


def update_meal(page_id: str, updates: dict) -> dict:
    return _generic_update(FOOD_PLANNER_SCHEMA, page_id, updates)


# ── Topics (Knowledge Map) ───────────────────────────────────────────────────

def create_topic(fields: dict) -> dict:
    return _generic_create("topics", TOPICS_SCHEMA, fields,
                           "Topic", auto_date=False)


def list_topics(filters: dict | None = None, limit: int = 50) -> list[dict]:
    return _generic_list("topics", TOPICS_SCHEMA, filters=filters,
                         sort_prop="Topic", sort_dir="ascending", limit=limit)


def find_topic(name: str) -> dict | None:
    return _generic_find("topics", TOPICS_SCHEMA, name, "Topic")


def update_topic(page_id: str, updates: dict) -> dict:
    return _generic_update(TOPICS_SCHEMA, page_id, updates)


# ── Problem Practice ─────────────────────────────────────────────────────────

def log_problem(fields: dict) -> dict:
    return _generic_create("problem_practice", PROBLEM_PRACTICE_SCHEMA, fields,
                           "Problem Name", auto_date=False)


def list_problems(filters: dict | None = None, limit: int = 20) -> list[dict]:
    return _generic_list("problem_practice", PROBLEM_PRACTICE_SCHEMA, filters=filters,
                         sort_prop="Revisit Date", sort_dir="ascending", limit=limit)


def find_problem(name: str) -> dict | None:
    return _generic_find("problem_practice", PROBLEM_PRACTICE_SCHEMA, name, "Problem Name")


def update_problem(page_id: str, updates: dict) -> dict:
    return _generic_update(PROBLEM_PRACTICE_SCHEMA, page_id, updates)
