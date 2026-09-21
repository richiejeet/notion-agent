"""
All Notion API operations for LifeHQ — uses the Notion REST API directly via requests.
Covers all 20 databases: Projects, Tasks, Daily Log, Study Sessions, Issues, Ideas,
Engagements, Gym Sessions, Gym Exercises, Swimming, Identity Log, Archetypes,
Food Planner, Topics, Problem Practice, Investments, Deliverables, Training Programs,
Tech Modules, Positioning Assets.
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

DELIVERABLES_SCHEMA: dict[str, str] = {
    "Deliverable":       "title",
    "Status":            "status",
    "Type":              "select",
    "Owner":             "select",
    "Definition of Done":"rich_text",
    "Notes":             "rich_text",
    "Artifacts/Links":   "url",
    # Due is a rollup — read-only
}

TRAINING_PROGRAMS_SCHEMA: dict[str, str] = {
    "Program Name":   "title",
    "Status":         "status",
    "Focus":          "select",
    "Duration Weeks": "number",
    "Start Date":     "date",
    "End Date":       "date",
    "Goal":           "rich_text",
    "Notes":          "rich_text",
}

TECH_MODULES_SCHEMA: dict[str, str] = {
    "Module":        "title",
    "Status":        "status",
    "Category":      "select",
    "Stack":         "multi_select",
    "Testing Level": "select",
    "Interface":     "rich_text",
    "Documentation": "url",
    "Repo / Path":   "url",
    "Notes":         "rich_text",
    "Last Updated":  "date",
}

POSITIONING_ASSETS_SCHEMA: dict[str, str] = {
    "Asset Name":   "title",
    "Status":       "status",
    "Asset Type":   "select",
    "Target Use":   "select",
    "Impact Level": "select",
    "Tags":         "multi_select",
    "Proof Link":   "url",
    "Notes":        "rich_text",
    "Last Updated": "date",
}

INVESTMENTS_SCHEMA: dict[str, str] = {
    # Fetched live — will be populated on first use via self_patch or manually
}


# ── Select/status/multi_select options (from live Notion schemas) ─────────────
# Key: (db_key, field_name) → list of allowed option strings

SELECT_OPTIONS: dict[tuple[str, str], list[str]] = {
    # Projects
    ("projects", "Status"):           ["Idea", "Planned", "Building", "Polish", "Shipped", "Paused", "Active", "Next"],
    ("projects", "Priority"):         ["P0 · Now", "P1 · Next", "P2 · Later", "P3 · Backlog"],
    ("projects", "Domain"):           ["AI & ML", "OR/Optimization", "Systems", "Web Development", "Data Science", "Ethics & Governance", "Other", "MLOps", "ML Evaluation", "Monitoring", "Portfolio", "AI", "Infra", "AI / Quant", "AI Automation / Local AI Tools"],
    ("projects", "Tier"):             ["Flagship", "Supporting", "Micro", "Infra/Tooling", "Meta"],
    ("projects", "Ethics flags"):     ["Privacy", "Bias", "Safety", "Transparency", "Data Usage", "Consent", "Accessibility", "Explainability"],
    # Tasks
    ("tasks", "Status"):              ["Waiting", "Inbox", "Next", "In progress", "Done"],
    ("tasks", "Priority"):            ["P1 - Critical", "P2 - Important", "P3 - Nice"],
    ("tasks", "Area"):                ["Work", "Study", "Projects", "People", "Home", "Money", "Body", "Psych"],
    ("tasks", "Time Estimate"):       ["Quick (<15min)", "Short (15-30min)", "Medium (30-60min)", "Long (1-2hrs)", "Extended (>2hrs)"],
    # Daily Log
    ("daily_log", "Day Type"):        ["Deep Work", "Mixed", "Light", "Social", "Chaos", "Recovery"],
    ("daily_log", "Areas Touched"):   ["Psych", "Body", "Study", "Work", "Money", "Home", "Projects", "People", "Infra"],
    ("daily_log", "Mood Snapshot"):   ["Up", "OK", "Low", "Anxious", "Angry", "Numb"],
    # Study Sessions
    ("study_sessions", "Session Type"):   ["Math", "ML", "Decision", "Systems"],
    ("study_sessions", "Depth Level"):    ["Light", "Medium", "Deep"],
    ("study_sessions", "Output Produced"):["Derivation", "Notes", "Code", "Practice"],
    # Issues
    ("issues", "Status"):             ["Open", "Doing", "Fixed", "Wont Fix"],
    ("issues", "Severity"):           ["S1 (Critical)", "S2 (High)", "S3 (Medium)", "S4 (Low)"],
    ("issues", "Type"):               ["Bug", "Feature Request", "Regression", "Performance", "Docs", "Question"],
    # Ideas
    ("ideas", "Area"):                ["Projects", "Career", "Body", "Money", "Relationships", "Personal Growth", "Home", "Learning"],
    ("ideas", "Potential Tier"):      ["Flagship", "Supporting", "Micro", "Infra"],
    # Engagements
    ("engagements", "Status"):        ["Active", "On Hold", "Completed", "Cancelled"],
    ("engagements", "Engagement Type"):["Tutoring", "Freelance Project"],
    ("engagements", "Domain"):        ["Math", "ML", "Optimization", "Mixed"],
    ("engagements", "Strategic Value"):["High", "Medium", "Low"],
    # Gym Sessions
    ("gym_sessions", "Focus"):        ["Push", "Pull", "Legs", "Core", "Full Body"],
    ("gym_sessions", "Energy Level"): ["Low", "Medium", "High"],
    ("gym_sessions", "Perceived Effort"):["Easy", "Moderate", "Hard", "Very Hard"],
    # Gym Exercises
    ("gym_exercises", "Muscle"):      ["Chest", "Back", "Legs", "Shoulders", "Arms", "Core"],
    ("gym_exercises", "Equipment"):   ["Barbell", "Dumbbell", "Cable", "Machine", "Bodyweight"],
    ("gym_exercises", "Difficulty"):   ["Beginner", "Intermediate", "Advanced"],
    # Swimming
    ("swimming", "Focus Type"):       ["Technique", "Endurance", "Speed", "Breath Control", "Recovery", "Strength", "Flexibility", "Race Prep"],
    ("swimming", "Energy Level"):     ["Very Low", "Low", "Moderate", "High", "Peak"],
    ("swimming", "Perceived Effort"): ["Easy", "Moderate", "Hard", "Very Hard", "Exhausting"],
    ("swimming", "Breathing Difficulty"):["None", "Slight", "Moderate", "High", "Very High"],
    # Identity Log
    ("identity_log", "Dominant State"):["Focused", "Disciplined", "Distracted", "Exhausted", "Reactive"],
    # Archetypes
    ("archetypes", "Status"):         ["Emerging", "Active", "Balanced", "Dormant"],
    # Food Planner
    ("food_planner", "Meal Type"):    ["Breakfast", "Lunch", "Dinner", "Snack"],
    ("food_planner", "Category"):     ["Cutting", "Maintenance", "Recovery"],
    ("food_planner", "Effort Level"): ["Minimal", "Simple", "Cook"],
    ("food_planner", "Typical Time"): ["Morning", "Afternoon", "Evening"],
    # Topics
    ("topics", "Layer"):              ["Math", "Applied ML", "Decision", "Systems"],
    ("topics", "Subdomain"):          ["Linear Algebra", "Probability", "Optimization", "Regression", "Forecasting", "Deep Learning", "Reinforcement Learning", "Causal Inference", "Experimentation", "Production ML", "Data Engineering"],
    ("topics", "Status"):             ["Not Started", "Learning", "Revising", "Done once", "Strong"],
    ("topics", "Mastery Level"):      ["0 - No Knowledge", "1 - Beginner", "2 - Basic", "3 - Intermediate", "4 - Advanced", "5 - Expert"],
    ("topics", "Priority"):           ["High", "Medium", "Low"],
    # Problem Practice
    ("problem_practice", "Difficulty"):["Easy", "Medium", "Hard"],
    ("problem_practice", "Source"):    ["LeetCode", "Textbook", "Custom", "Project-driven"],
    ("problem_practice", "Solved?"):   ["Yes", "Partial", "No"],
    ("problem_practice", "Mistake Type"):["Conceptual", "Implementation", "Careless"],
    # Deliverables
    ("deliverables", "Status"):        ["Not started", "In progress", "Done", "Blocked"],
    ("deliverables", "Type"):          ["MVP", "Demo", "Write-up", "Refactor", "Release", "Experiment", "Doc"],
    ("deliverables", "Owner"):         ["Me", "Team Member", "Manager", "Client", "External Partner", "Unassigned", "rj"],
    # Training Programs
    ("training_programs", "Status"):   ["Not Started", "In Progress", "Paused", "Completed"],
    ("training_programs", "Focus"):    ["Strength", "Cardio", "Flexibility", "Weight Loss", "Muscle Building", "Endurance", "Mobility", "Power", "Hybrid", "Cutting"],
    # Tech Modules
    ("tech_modules", "Status"):        ["Idea", "Active", "Stable", "Deprecated"],
    ("tech_modules", "Category"):      ["Template", "Library", "Service", "CLI", "Notebook", "Docs", "Script"],
    ("tech_modules", "Stack"):         ["Python", "JavaScript", "C++", "Java", "React", "Node.js", "Vosk", "Plotly", "TensorFlow", "SQL", "Git", "Hydra", "OmegaConf", "pytest", "ruff", "black", "pre-commit", "GitHub Actions", "pandas", "scikit-learn", "matplotlib", "NumPy", "SciPy", "Typer", "Jinja2", "Markdown", "JSON"],
    ("tech_modules", "Testing Level"): ["None", "Minimal", "Basic", "Good", "Solid", "Comprehensive"],
    # Positioning Assets
    ("positioning_assets", "Status"):  ["Planned", "Building", "Published"],
    ("positioning_assets", "Asset Type"):["Repo", "Case Study", "Demo", "Report"],
    ("positioning_assets", "Target Use"):["Upwork", "MSDSM", "Portfolio", "Mixed"],
    ("positioning_assets", "Impact Level"):["High", "Medium", "Low"],
    ("positioning_assets", "Tags"):    ["ML Evaluation", "Optimization", "Forecasting", "Financial ML", "Linear Algebra", "Probability", "Causal Inference", "Deep Learning", "Production ML", "Data Engineering", "Ethics"],
}


# ── Relation fields (high/medium value, from live Notion schemas) ─────────────
# Key: db_key → {field_name: target_db_key}

RELATION_FIELDS: dict[str, dict[str, str]] = {
    "projects":         {"Engagements": "engagements", "Topics": "topics", "Tasks": "tasks",
                         "Milestones": "deliverables", "Tech Module": "tech_modules",
                         "Positioning Assets": "positioning_assets"},
    "tasks":            {"Project": "projects", "Engagements": "engagements", "Day": "daily_log",
                         "Study Sessions": "study_sessions", "Deliverables": "deliverables"},
    "daily_log":        {"Tasks": "tasks", "Study Sessions": "study_sessions",
                         "Gym Sessions": "gym_sessions", "Swimming Sessions": "swimming",
                         "Identity Log": "identity_log", "Food": "food_planner"},
    "study_sessions":   {"Topics Covered": "topics", "Linked Tasks": "tasks",
                         "Problem Practice": "problem_practice", "Daily Log": "daily_log"},
    "issues":           {"Project": "projects", "Tasks": "tasks",
                         "Deliverable": "deliverables"},
    # ideas has no relation fields (Linked Project is a text field)
    "gym_sessions":     {"Gym Exercises": "gym_exercises", "Daily Log": "daily_log",
                         "Training Programs": "training_programs"},
    "swimming":         {"Daily Log": "daily_log", "Training Programs": "training_programs"},
    "identity_log":     {"Archetype": "archetypes", "Daily Log": "daily_log"},
    "archetypes":       {"Identity Log": "identity_log"},
    "food_planner":     {"Daily Log": "daily_log"},
    "topics":           {"Study Sessions": "study_sessions", "Problem Practice": "problem_practice",
                         "Projects (Master)": "projects"},
    "problem_practice": {"Topic": "topics", "Linked Project": "projects",
                         "Study Sessions": "study_sessions"},
    "deliverables":     {"Project": "projects", "Tasks": "tasks",
                         "Dependencies": "deliverables", "Positioning Assets": "positioning_assets"},
    "training_programs": {"Gym Sessions": "gym_sessions", "Swimming Sessions": "swimming"},
    "tech_modules":     {"Projects": "projects", "Dependencies": "tech_modules"},
    "positioning_assets": {"Project": "projects", "Deliverables": "deliverables",
                           "Engagements": "engagements"},
}


# ── Action registry (maps create/log actions to their DB metadata) ────────────

ACTION_REGISTRY: dict[str, tuple] = {
    "create_project":          ("projects",           PROJECTS_SCHEMA,           "Project",        False),
    "create_task":             ("tasks",              TASKS_SCHEMA,              "Task",           False),
    "add_daily_log":           ("daily_log",          DAILY_LOG_SCHEMA,          "Name",           True),
    "log_study_session":       ("study_sessions",     STUDY_SESSIONS_SCHEMA,     "Session Title",  True),
    "log_issue":               ("issues",             ISSUES_SCHEMA,             "Issue",          True),
    "add_idea":                ("ideas",              IDEAS_SCHEMA,              "Idea",           True),
    "log_gym_session":         ("gym_sessions",       GYM_SESSIONS_SCHEMA,       "Session",        True),
    "log_swimming":            ("swimming",           SWIMMING_SCHEMA,           "Session",        True),
    "log_identity":            ("identity_log",       IDENTITY_LOG_SCHEMA,       "Entry",          True),
    "create_archetype":        ("archetypes",         ARCHETYPES_SCHEMA,         "Archetype Name", False),
    "log_meal":                ("food_planner",       FOOD_PLANNER_SCHEMA,       "Meal Name",      False),
    "create_topic":            ("topics",             TOPICS_SCHEMA,             "Topic",          False),
    "log_problem":             ("problem_practice",   PROBLEM_PRACTICE_SCHEMA,   "Problem Name",   False),
    "create_deliverable":      ("deliverables",       DELIVERABLES_SCHEMA,       "Deliverable",    False),
    "create_training_program": ("training_programs",  TRAINING_PROGRAMS_SCHEMA,  "Program Name",   False),
    "create_tech_module":      ("tech_modules",       TECH_MODULES_SCHEMA,       "Module",         False),
    "create_positioning_asset":("positioning_assets",  POSITIONING_ASSETS_SCHEMA, "Asset Name",     False),
}


# ── Update registry (maps update actions to their DB key) ────────────────────

UPDATE_REGISTRY: dict[str, str] = {
    "update_project":           "projects",
    "update_task":              "tasks",
    "update_daily_log":         "daily_log",
    "update_issue":             "issues",
    "update_idea":              "ideas",
    "update_archetype":         "archetypes",
    "update_meal":              "food_planner",
    "update_topic":             "topics",
    "update_problem":           "problem_practice",
    "update_deliverable":       "deliverables",
    "update_training_program":  "training_programs",
    "update_tech_module":       "tech_modules",
    "update_positioning_asset": "positioning_assets",
}


# ── Smart defaults for relation option queries ───────────────────────────────

RELATION_QUERY_DEFAULTS: dict[str, dict] = {
    "tasks": {
        "filter": {"property": "Status", "status": {"does_not_equal": "Done"}},
        "sorts":  [{"property": "Due", "direction": "ascending"}],
    },
    "projects": {
        "filter": {"or": [
            {"property": "Status", "select": {"equals": "Building"}},
            {"property": "Status", "select": {"equals": "Active"}},
            {"property": "Status", "select": {"equals": "Planned"}},
            {"property": "Status", "select": {"equals": "Next"}},
        ]},
        "sorts": [{"property": "Priority", "direction": "ascending"}],
    },
    "issues": {
        "filter": {"and": [
            {"property": "Status", "select": {"does_not_equal": "Fixed"}},
            {"property": "Status", "select": {"does_not_equal": "Wont Fix"}},
        ]},
    },
    "deliverables": {
        "filter": {"property": "Status", "status": {"does_not_equal": "Done"}},
    },
    "training_programs": {
        "filter": {"property": "Status", "status": {"does_not_equal": "Completed"}},
    },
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
    if prop_type == "relation":
        # value should be a list of page IDs
        ids = value if isinstance(value, list) else [value]
        return {"relation": [{"id": pid} for pid in ids]}
    return None


def _extract_titles(pages: list) -> list[dict]:
    """Extract [{"_id": page_id, "name": title}, ...] from raw Notion pages."""
    results = []
    for p in pages:
        title = ""
        for _, prop in p.get("properties", {}).items():
            if prop.get("type") == "title":
                title = "".join(t.get("plain_text", "") for t in prop.get("title", []))
                break
        if title:
            results.append({"_id": p["id"], "name": title})
    return results


def fetch_relation_options(db_key: str, limit: int = 30) -> list[dict]:
    """Fetch entries from a target DB for relation autocomplete.
    Uses smart defaults (filtering/sorting) when available.
    Returns [{"_id": "page-id", "name": "title-text"}, ...]."""
    db_id = DATABASES.get(db_key)
    if not db_id:
        return []
    defaults = RELATION_QUERY_DEFAULTS.get(db_key, {})
    body: dict = {"page_size": limit}
    if defaults.get("filter"):
        body["filter"] = defaults["filter"]
    if defaults.get("sorts"):
        body["sorts"] = defaults["sorts"]
    pages = _query_db(db_id, body, page_size=limit)
    return _extract_titles(pages)


def search_relation_options(db_key: str, query: str, limit: int = 10) -> list[dict]:
    """Search a database by title substring for autocomplete.
    Combines title-contains filter with smart defaults (e.g. exclude Done tasks)."""
    db_id = DATABASES.get(db_key)
    if not db_id:
        return []
    # Find the title property name from the schema
    title_prop = None
    for reg_entry in ACTION_REGISTRY.values():
        if reg_entry[0] == db_key:
            for field, ftype in reg_entry[1].items():
                if ftype == "title":
                    title_prop = field
                    break
            break
    if not title_prop:
        # Fallback: scan all schemas
        all_schemas = [
            ("projects", PROJECTS_SCHEMA), ("tasks", TASKS_SCHEMA),
            ("daily_log", DAILY_LOG_SCHEMA), ("study_sessions", STUDY_SESSIONS_SCHEMA),
            ("issues", ISSUES_SCHEMA), ("ideas", IDEAS_SCHEMA),
            ("engagements", ENGAGEMENTS_SCHEMA), ("gym_sessions", GYM_SESSIONS_SCHEMA),
            ("gym_exercises", GYM_EXERCISES_SCHEMA), ("swimming", SWIMMING_SCHEMA),
            ("identity_log", IDENTITY_LOG_SCHEMA), ("archetypes", ARCHETYPES_SCHEMA),
            ("food_planner", FOOD_PLANNER_SCHEMA), ("topics", TOPICS_SCHEMA),
            ("problem_practice", PROBLEM_PRACTICE_SCHEMA),
            ("deliverables", DELIVERABLES_SCHEMA),
            ("training_programs", TRAINING_PROGRAMS_SCHEMA),
            ("tech_modules", TECH_MODULES_SCHEMA),
            ("positioning_assets", POSITIONING_ASSETS_SCHEMA),
        ]
        for sk, schema in all_schemas:
            if sk == db_key:
                for field, ftype in schema.items():
                    if ftype == "title":
                        title_prop = field
                        break
                break
    if not title_prop:
        return []
    title_filter = {"property": title_prop, "title": {"contains": query}}
    defaults = RELATION_QUERY_DEFAULTS.get(db_key, {})
    if defaults.get("filter"):
        combined_filter = {"and": [title_filter, defaults["filter"]]}
    else:
        combined_filter = title_filter
    body: dict = {"filter": combined_filter, "page_size": limit}
    if defaults.get("sorts"):
        body["sorts"] = defaults["sorts"]
    pages = _query_db(db_id, body, page_size=limit)
    return _extract_titles(pages)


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


def _generic_update(schema: dict, page_id: str, updates: dict,
                    relations: dict | None = None) -> dict:
    """Shared update function for any database."""
    props, skipped = _build_props(schema, updates)
    if relations:
        for field_name, page_ids in relations.items():
            props[field_name] = {"relation": [{"id": pid} for pid in page_ids]}
    if not props:
        return {"error": f"No valid fields. Skipped: {skipped}"}
    result = _patch(f"/pages/{page_id}", {"properties": props})
    return {"updated": list(props.keys()), "skipped": skipped, "page_id": result["id"]}


def _generic_create(db_key: str, schema: dict, fields: dict,
                    title_field: str, auto_date: bool = True,
                    relations: dict | None = None) -> dict:
    """Shared create/log function for any database."""
    props, skipped = _build_props(schema, fields)
    if title_field not in props:
        return {"error": f"'{title_field}' is required."}
    if auto_date and "Date" in schema and "Date" not in props:
        props["Date"] = _fmt("date", _date.today().isoformat())
    if relations:
        for field_name, page_ids in relations.items():
            props[field_name] = {"relation": [{"id": pid} for pid in page_ids]}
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

def list_projects(filters: dict | None = None, limit: int = 50,
                  sort_prop: str | None = None,
                  sort_dir: str = "ascending") -> list[dict]:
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
    if sort_prop:
        body["sorts"] = [{"property": sort_prop, "direction": sort_dir}]
    body["page_size"] = limit
    return [_flatten(p) for p in _query_db(DATABASES["projects"], body, page_size=limit)]


def find_project(name: str) -> dict | None:
    projects = list_projects()
    candidates = {
        p.get("Project", "").lower().replace("_", " "): p
        for p in projects if p.get("Project")
    }
    return _fuzzy_find(name, candidates)


def update_project(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    aliased, skipped_aliases = {}, []
    for k, v in updates.items():
        if k.lower() in ("deadline", "due", "due date"):
            skipped_aliases.append(f"{k!r} → use 'Last Updated' (Deadline is a rollup)")
        else:
            aliased[k] = v
    props, skipped = _build_props(PROJECTS_SCHEMA, aliased)
    skipped.extend(skipped_aliases)
    if relations:
        for field_name, page_ids in relations.items():
            props[field_name] = {"relation": [{"id": pid} for pid in page_ids]}
    if not props:
        return {"error": f"No valid fields. Skipped: {skipped}"}
    result = _patch(f"/pages/{page_id}", {"properties": props})
    return {"updated": list(props.keys()), "skipped": skipped, "page_id": result["id"]}


def create_project(fields: dict, relations: dict | None = None) -> dict:
    props, skipped = _build_props(PROJECTS_SCHEMA, fields)
    if "Project" not in props:
        return {"error": "'Project' (name) is required."}
    if relations:
        for fn, pids in relations.items():
            props[fn] = {"relation": [{"id": pid} for pid in pids]}
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["projects"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


# ── Tasks ──────────────────────────────────────────────────────────────────────

def list_tasks(filters: dict | None = None, include_done: bool = False,
               limit: int = 20, sort_prop: str | None = None,
               sort_dir: str = "ascending") -> list[dict]:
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
    body["sorts"] = [{"property": sort_prop or "Due", "direction": sort_dir}]
    body["page_size"] = limit
    return [_flatten(p) for p in _query_db(DATABASES["tasks"], body, page_size=limit)]


def find_task(name: str) -> dict | None:
    tasks = list_tasks(include_done=False)
    candidates = {t.get("Task", "").lower(): t for t in tasks if t.get("Task")}
    return _fuzzy_find(name, candidates)


def create_task(fields: dict, relations: dict | None = None) -> dict:
    props, skipped = _build_props(TASKS_SCHEMA, fields)
    if "Task" not in props:
        return {"error": "'Task' name is required."}
    if relations:
        for fn, pids in relations.items():
            props[fn] = {"relation": [{"id": pid} for pid in pids]}
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["tasks"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def update_task(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    props, skipped = _build_props(TASKS_SCHEMA, updates)
    if relations:
        for field_name, page_ids in relations.items():
            props[field_name] = {"relation": [{"id": pid} for pid in page_ids]}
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

def add_daily_log(fields: dict, relations: dict | None = None) -> dict:
    props, skipped = _build_props(DAILY_LOG_SCHEMA, fields)
    today = _date.today().isoformat()
    if "Name" not in props:
        props["Name"] = _fmt("title", today)
    if "Date" not in props:
        props["Date"] = _fmt("date", today)
    if relations:
        for fn, pids in relations.items():
            props[fn] = {"relation": [{"id": pid} for pid in pids]}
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


def update_daily_log(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    props, skipped = _build_props(DAILY_LOG_SCHEMA, updates)
    if relations:
        for field_name, page_ids in relations.items():
            props[field_name] = {"relation": [{"id": pid} for pid in page_ids]}
    if not props:
        return {"error": f"No valid fields. Skipped: {skipped}"}
    result = _patch(f"/pages/{page_id}", {"properties": props})
    return {"updated": list(props.keys()), "skipped": skipped}


def list_daily_logs(limit: int = 7, filters: dict | None = None,
                    sort_prop: str | None = None,
                    sort_dir: str = "descending") -> list[dict]:
    body = _build_filter(DAILY_LOG_SCHEMA, filters or {})
    body["sorts"] = [{"property": sort_prop or "Date", "direction": sort_dir}]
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

def log_study_session(fields: dict, relations: dict | None = None) -> dict:
    props, skipped = _build_props(STUDY_SESSIONS_SCHEMA, fields)
    if "Session Title" not in props:
        props["Session Title"] = _fmt("title", f"Session {_date.today().isoformat()}")
    if "Date" not in props:
        props["Date"] = _fmt("date", _date.today().isoformat())
    if relations:
        for fn, pids in relations.items():
            props[fn] = {"relation": [{"id": pid} for pid in pids]}
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["study_sessions"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def list_study_sessions(limit: int = 5, filters: dict | None = None,
                        sort_prop: str | None = None,
                        sort_dir: str = "descending") -> list[dict]:
    return _generic_list("study_sessions", STUDY_SESSIONS_SCHEMA,
                         filters=filters, sort_prop=sort_prop or "Date",
                         sort_dir=sort_dir, limit=limit)


# ── Issues ─────────────────────────────────────────────────────────────────────

def log_issue(fields: dict, relations: dict | None = None) -> dict:
    props, skipped = _build_props(ISSUES_SCHEMA, fields)
    if "Issue" not in props:
        return {"error": "Issue title is required."}
    if "Date Reported" not in props:
        props["Date Reported"] = _fmt("date", _date.today().isoformat())
    if "Status" not in props:
        props["Status"] = _fmt("select", "Open")
    if relations:
        for fn, pids in relations.items():
            props[fn] = {"relation": [{"id": pid} for pid in pids]}
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["issues"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def list_issues(open_only: bool = True, filters: dict | None = None,
                limit: int = 50, sort_prop: str | None = None,
                sort_dir: str = "descending") -> list[dict]:
    base = []
    if open_only and not (filters and "Status" in filters):
        base.append({"property": "Status", "select": {"equals": "Open"}})
    return _generic_list("issues", ISSUES_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Severity", sort_dir=sort_dir,
                         limit=limit, base_conditions=base)


def find_issue(name: str) -> dict | None:
    return _generic_find("issues", ISSUES_SCHEMA, name, "Issue")


def update_issue(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(ISSUES_SCHEMA, page_id, updates, relations)


# ── Ideas Inbox ────────────────────────────────────────────────────────────────

def add_idea(fields: dict, relations: dict | None = None) -> dict:
    props, skipped = _build_props(IDEAS_SCHEMA, fields)
    if "Idea" not in props:
        return {"error": "Idea title is required."}
    if "Captured" not in props:
        props["Captured"] = _fmt("date", _date.today().isoformat())
    if relations:
        for fn, pids in relations.items():
            props[fn] = {"relation": [{"id": pid} for pid in pids]}
    result = _post("/pages", {
        "parent":     {"database_id": DATABASES["ideas"]},
        "properties": props,
    })
    return {"created": result["id"], "url": result["url"], "skipped": skipped}


def list_ideas(filters: dict | None = None, limit: int = 20,
               sort_prop: str | None = None,
               sort_dir: str = "descending") -> list[dict]:
    return _generic_list("ideas", IDEAS_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Captured", sort_dir=sort_dir,
                         limit=limit)


def find_idea(name: str) -> dict | None:
    return _generic_find("ideas", IDEAS_SCHEMA, name, "Idea")


def update_idea(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(IDEAS_SCHEMA, page_id, updates, relations)


# ── Engagements ────────────────────────────────────────────────────────────────

def list_engagements(active_only: bool = True, filters: dict | None = None,
                     limit: int = 50, sort_prop: str | None = None,
                     sort_dir: str = "descending") -> list[dict]:
    base = []
    if active_only and not (filters and "Status" in filters):
        base.append({"property": "Status", "status": {"equals": "Active"}})
    return _generic_list("engagements", ENGAGEMENTS_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Start Date", sort_dir=sort_dir,
                         limit=limit, base_conditions=base)


# ── Gym Sessions ───────────────────────────────────────────────────────────────

def log_gym_session(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("gym_sessions", GYM_SESSIONS_SCHEMA, fields, "Session",
                           relations=relations)


def list_gym_sessions(filters: dict | None = None, limit: int = 10,
                      sort_prop: str | None = None,
                      sort_dir: str = "descending") -> list[dict]:
    return _generic_list("gym_sessions", GYM_SESSIONS_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Date", sort_dir=sort_dir, limit=limit)


# ── Gym Exercises (read-only reference library) ───────────────────────────────

def list_gym_exercises(filters: dict | None = None, limit: int = 50,
                       sort_prop: str | None = None,
                       sort_dir: str = "ascending") -> list[dict]:
    return _generic_list("gym_exercises", GYM_EXERCISES_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Exercise", sort_dir=sort_dir, limit=limit)


# ── Swimming Sessions ─────────────────────────────────────────────────────────

def log_swimming(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("swimming", SWIMMING_SCHEMA, fields, "Session",
                           relations=relations)


def list_swimming(filters: dict | None = None, limit: int = 10,
                  sort_prop: str | None = None,
                  sort_dir: str = "descending") -> list[dict]:
    return _generic_list("swimming", SWIMMING_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Date", sort_dir=sort_dir, limit=limit)


# ── Identity Log ──────────────────────────────────────────────────────────────

def log_identity(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("identity_log", IDENTITY_LOG_SCHEMA, fields, "Entry",
                           relations=relations)


def list_identity_log(filters: dict | None = None, limit: int = 10,
                      sort_prop: str | None = None,
                      sort_dir: str = "descending") -> list[dict]:
    return _generic_list("identity_log", IDENTITY_LOG_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Date", sort_dir=sort_dir, limit=limit)


# ── Archetype Tracker ─────────────────────────────────────────────────────────

def create_archetype(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("archetypes", ARCHETYPES_SCHEMA, fields,
                           "Archetype Name", auto_date=False, relations=relations)


def list_archetypes(filters: dict | None = None, limit: int = 20,
                    sort_prop: str | None = None,
                    sort_dir: str = "descending") -> list[dict]:
    return _generic_list("archetypes", ARCHETYPES_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Last Observed", sort_dir=sort_dir, limit=limit)


def find_archetype(name: str) -> dict | None:
    return _generic_find("archetypes", ARCHETYPES_SCHEMA, name, "Archetype Name")


def update_archetype(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(ARCHETYPES_SCHEMA, page_id, updates, relations)


# ── Food Planner ──────────────────────────────────────────────────────────────

def log_meal(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("food_planner", FOOD_PLANNER_SCHEMA, fields,
                           "Meal Name", auto_date=False, relations=relations)


def list_meals(filters: dict | None = None, limit: int = 20,
               sort_prop: str | None = None,
               sort_dir: str = "descending") -> list[dict]:
    return _generic_list("food_planner", FOOD_PLANNER_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Last Made", sort_dir=sort_dir, limit=limit)


def find_meal(name: str) -> dict | None:
    return _generic_find("food_planner", FOOD_PLANNER_SCHEMA, name, "Meal Name")


def update_meal(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(FOOD_PLANNER_SCHEMA, page_id, updates, relations)


# ── Topics (Knowledge Map) ───────────────────────────────────────────────────

def create_topic(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("topics", TOPICS_SCHEMA, fields,
                           "Topic", auto_date=False, relations=relations)


def list_topics(filters: dict | None = None, limit: int = 50,
                sort_prop: str | None = None,
                sort_dir: str = "ascending") -> list[dict]:
    return _generic_list("topics", TOPICS_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Topic", sort_dir=sort_dir, limit=limit)


def find_topic(name: str) -> dict | None:
    return _generic_find("topics", TOPICS_SCHEMA, name, "Topic")


def update_topic(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(TOPICS_SCHEMA, page_id, updates, relations)


# ── Problem Practice ─────────────────────────────────────────────────────────

def log_problem(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("problem_practice", PROBLEM_PRACTICE_SCHEMA, fields,
                           "Problem Name", auto_date=False, relations=relations)


def list_problems(filters: dict | None = None, limit: int = 20,
                  sort_prop: str | None = None,
                  sort_dir: str = "ascending") -> list[dict]:
    return _generic_list("problem_practice", PROBLEM_PRACTICE_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Revisit Date", sort_dir=sort_dir, limit=limit)


def find_problem(name: str) -> dict | None:
    return _generic_find("problem_practice", PROBLEM_PRACTICE_SCHEMA, name, "Problem Name")


def update_problem(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(PROBLEM_PRACTICE_SCHEMA, page_id, updates, relations)


# ── Deliverables ─────────────────────────────────────────────────────────────

def create_deliverable(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("deliverables", DELIVERABLES_SCHEMA, fields,
                           "Deliverable", auto_date=False, relations=relations)


def list_deliverables(filters: dict | None = None, limit: int = 20,
                      sort_prop: str | None = None,
                      sort_dir: str = "ascending") -> list[dict]:
    base = []
    if not (filters and "Status" in filters):
        base.append({"property": "Status", "status": {"does_not_equal": "Done"}})
    return _generic_list("deliverables", DELIVERABLES_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Deliverable", sort_dir=sort_dir,
                         limit=limit, base_conditions=base)


def find_deliverable(name: str) -> dict | None:
    return _generic_find("deliverables", DELIVERABLES_SCHEMA, name, "Deliverable")


def update_deliverable(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(DELIVERABLES_SCHEMA, page_id, updates, relations)


# ── Training Programs ────────────────────────────────────────────────────────

def create_training_program(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("training_programs", TRAINING_PROGRAMS_SCHEMA, fields,
                           "Program Name", auto_date=False, relations=relations)


def list_training_programs(filters: dict | None = None, limit: int = 20,
                           sort_prop: str | None = None,
                           sort_dir: str = "descending") -> list[dict]:
    return _generic_list("training_programs", TRAINING_PROGRAMS_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Start Date", sort_dir=sort_dir, limit=limit)


def find_training_program(name: str) -> dict | None:
    return _generic_find("training_programs", TRAINING_PROGRAMS_SCHEMA, name, "Program Name")


def update_training_program(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(TRAINING_PROGRAMS_SCHEMA, page_id, updates, relations)


# ── Tech Modules ─────────────────────────────────────────────────────────────

def create_tech_module(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("tech_modules", TECH_MODULES_SCHEMA, fields,
                           "Module", auto_date=False, relations=relations)


def list_tech_modules(filters: dict | None = None, limit: int = 50,
                      sort_prop: str | None = None,
                      sort_dir: str = "ascending") -> list[dict]:
    return _generic_list("tech_modules", TECH_MODULES_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Module", sort_dir=sort_dir, limit=limit)


def find_tech_module(name: str) -> dict | None:
    return _generic_find("tech_modules", TECH_MODULES_SCHEMA, name, "Module")


def update_tech_module(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(TECH_MODULES_SCHEMA, page_id, updates, relations)


# ── Positioning Assets ───────────────────────────────────────────────────────

def create_positioning_asset(fields: dict, relations: dict | None = None) -> dict:
    return _generic_create("positioning_assets", POSITIONING_ASSETS_SCHEMA, fields,
                           "Asset Name", auto_date=False, relations=relations)


def list_positioning_assets(filters: dict | None = None, limit: int = 20,
                            sort_prop: str | None = None,
                            sort_dir: str = "ascending") -> list[dict]:
    return _generic_list("positioning_assets", POSITIONING_ASSETS_SCHEMA, filters=filters,
                         sort_prop=sort_prop or "Asset Name", sort_dir=sort_dir, limit=limit)


def find_positioning_asset(name: str) -> dict | None:
    return _generic_find("positioning_assets", POSITIONING_ASSETS_SCHEMA, name, "Asset Name")


def update_positioning_asset(page_id: str, updates: dict, relations: dict | None = None) -> dict:
    return _generic_update(POSITIONING_ASSETS_SCHEMA, page_id, updates, relations)
