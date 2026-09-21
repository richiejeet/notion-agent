#!/usr/bin/env python3
"""
notion-agent — natural language Notion LifeHQ manager.

Usage:
    python agent.py "<command>"       # single command, then exit
    python agent.py --chat            # interactive multi-turn session
    python agent.py --status          # workspace overview
    python agent.py --history         # recent command log
    python agent.py --refresh         # force cache refresh, then exit

Examples:
    python agent.py "show all P0 projects"
    python agent.py "what should i work on next"
    python agent.py "update financial_ml_lab status to Shipped"
    python agent.py "add task: fix regression bug, area Projects, due 2026-03-25"
    python agent.py "log study session: ML, deep, 90 minutes, output Code"
    python agent.py "add idea: build a CLI dashboard for LifeHQ, area Projects"
    python agent.py "update today's log: energy 4, day type Deep Work"
    python agent.py "log issue: data.py fails on missing column, severity S2 High"
    python agent.py "show open issues"
    python agent.py "show active engagements"
    python agent.py "remember that I finished the eval pipeline today"
"""
import json
import sys
import time
from pathlib import Path
from datetime import date

import ui

# Actions that mutate Notion — require user confirmation before running.
# patch_self is intentionally excluded: it runs its own diff-display + confirm flow.
WRITE_ACTIONS = {
    "update_project", "create_project",
    "create_task", "complete_task", "update_task",
    "add_daily_log", "update_daily_log",
    "log_study_session",
    "log_issue", "update_issue",
    "add_idea", "update_idea",
    "log_gym_session", "log_swimming", "log_identity",
    "create_archetype", "update_archetype",
    "log_meal", "update_meal",
    "create_topic", "update_topic",
    "log_problem", "update_problem",
    "create_deliverable", "update_deliverable",
    "create_training_program", "update_training_program",
    "create_tech_module", "update_tech_module",
    "create_positioning_asset", "update_positioning_asset",
    "update_context",
}

# Actions that go through interactive field-filling instead of simple y/n confirm.
from notion_ops import ACTION_REGISTRY, SELECT_OPTIONS, RELATION_FIELDS, UPDATE_REGISTRY
CREATE_ACTIONS = set(ACTION_REGISTRY.keys())

# ── Field name normalization ──────────────────────────────────────────────────
# Maps lowercase field names to their proper casing (as defined in schemas)
_FIELD_NAME_MAP = {
    "activation triggers": "Activation Triggers", "alignment score": "Alignment Score",
    "archetype name": "Archetype Name", "area": "Area", "areas touched": "Areas Touched",
    "artifacts/links": "Artifacts/Links", "asset name": "Asset Name",
    "asset type": "Asset Type", "backstroke distance (meters)": "Backstroke Distance (meters)",
    "big 3 done?": "Big 3 Done?", "breaststroke distance (meters)": "Breaststroke Distance (meters)",
    "breathing difficulty": "Breathing Difficulty", "calories": "Calories", "captured": "Captured",
    "category": "Category", "client / student": "Client / Student",
    "control strategies": "Control Strategies", "date": "Date", "date reported": "Date Reported",
    "day type": "Day Type", "definition of done": "Definition of Done", "deliverable": "Deliverable",
    "depth level": "Depth Level", "description": "Description", "difficulty": "Difficulty",
    "documentation": "Documentation", "domain": "Domain", "dominant state": "Dominant State",
    "due": "Due", "duration": "Duration", "duration (mins)": "Duration (mins)",
    "duration weeks": "Duration Weeks", "effort level": "Effort Level", "end date": "End Date",
    "energy (1–5)": "Energy (1–5)", "energy level": "Energy Level",
    "engagement name": "Engagement Name", "engagement type": "Engagement Type", "entry": "Entry",
    "equipment": "Equipment", "ethics flags": "Ethics flags", "exercise": "Exercise",
    "fast day": "Fast day", "fast day compatible": "Fast Day Compatible", "focus": "Focus",
    "focus type": "Focus Type", "freestyle distance (meters)": "Freestyle Distance (meters)",
    "go-to meal": "Go-To Meal", "goal": "Goal", "hours per week": "Hours per Week",
    "idea": "Idea", "impact level": "Impact Level", "interface": "Interface", "issue": "Issue",
    "last made": "Last Made", "last observed": "Last Observed", "last updated": "Last Updated",
    "last weight": "Last Weight", "layer": "Layer", "lesson": "Lesson",
    "linked project": "Linked Project", "logged-out time": "Logged-out Time",
    "longest continuous (m)": "Longest Continuous (m)", "main intent": "Main Intent",
    "mastery level": "Mastery Level", "meal name": "Meal Name", "meal type": "Meal Type",
    "mistake type": "Mistake Type", "module": "Module", "mood snapshot": "Mood Snapshot",
    "muscle": "Muscle", "myfitnesspal entry": "MyFitnessPal Entry", "name": "Name",
    "next milestone": "Next Milestone", "notes": "Notes", "one-liner": "One-liner",
    "outcome (ship cadence)": "Outcome (Ship cadence)", "outcome (ship criteria)": "Outcome (Ship criteria)",
    "output produced": "Output Produced", "owner": "Owner", "perceived effort": "Perceived Effort",
    "personal record": "Personal Record", "potential tier": "Potential Tier",
    "pr date": "PR Date", "priority": "Priority", "problem name": "Problem Name",
    "program name": "Program Name", "project": "Project", "proof link": "Proof Link",
    "protein priority": "Protein Priority", "rate": "Rate", "reflection": "Reflection",
    "repo / path": "Repo / Path", "repo/link": "Repo/Link", "reps": "Reps",
    "resources": "Resources", "response": "Response", "revisit date": "Revisit Date",
    "risks": "Risks", "score": "Score", "session": "Session", "session title": "Session Title",
    "session type": "Session Type", "sets": "Sets", "severity": "Severity",
    "sleep hours": "Sleep Hours", "solution notes": "Solution Notes", "solved?": "Solved?",
    "source": "Source", "stack": "Stack", "start date": "Start Date",
    "starting weight": "Starting Weight", "status": "Status", "strategic value": "Strategic Value",
    "strengths": "Strengths", "subdomain": "Subdomain", "tags": "Tags",
    "target resolution": "Target Resolution", "target use": "Target Use", "task": "Task",
    "testing level": "Testing Level", "tier": "Tier", "time (mins)": "Time (mins)",
    "time estimate": "Time Estimate", "time taken": "Time Taken", "topic": "Topic",
    "total distance (meters)": "Total Distance (meters)", "total revenue": "Total Revenue",
    "trigger": "Trigger", "type": "Type", "typical time": "Typical Time"
}

# ── Dispatcher ─────────────────────────────────────────────────────────────────

def dispatch(action: dict) -> None:
    import notion_ops as nc

    # Normalize sort_by: if LLM returns array, take first element, then fix casing
    if "sort_by" in action and isinstance(action["sort_by"], list):
        action["sort_by"] = action["sort_by"][0] if action["sort_by"] else None
    if "sort_by" in action and isinstance(action["sort_by"], str):
        action["sort_by"] = _FIELD_NAME_MAP.get(action["sort_by"].lower(), action["sort_by"])

    # Normalize sort_order (LLM sometimes says this) to sort_dir
    if "sort_order" in action and "sort_dir" not in action:
        sort_order = action.pop("sort_order")
        # LLM might return "asc" or "desc", but Notion expects "ascending"/"descending"
        sort_order = sort_order.lower() if isinstance(sort_order, str) else sort_order
        if sort_order in ("desc", "d", "descending", "DESC", "DESCENDING"):
            action["sort_dir"] = "descending"
        else:
            action["sort_dir"] = "ascending"

    # Also normalize sort_dir directly if it's abbreviated
    if "sort_dir" in action:
        sort_dir = action["sort_dir"]
        sort_dir = sort_dir.lower() if isinstance(sort_dir, str) else sort_dir
        if sort_dir in ("desc", "d", "descending"):
            action["sort_dir"] = "descending"
        elif sort_dir in ("asc", "a", "ascending"):
            action["sort_dir"] = "ascending"

    # Normalize filter field names to proper casing and fix invalid filter operators
    if "filters" in action and isinstance(action["filters"], dict):
        normalized_filters = {}
        for field_key, value in action["filters"].items():
            normalized_key = _FIELD_NAME_MAP.get(field_key.lower(), field_key)
            # Fix malformed filter values from LLM (e.g., {"less_than_or_equal_to": "P0 · Now"})
            # These should just be the simple value, not wrapped in an operator object
            if isinstance(value, dict):
                # If value is an operator dict like {"equals": "P0"}, extract just the value
                # Filters are expected to be simple: {"Priority": "P0"}, not {"Priority": {"equals": "P0"}}
                if "equals" in value:
                    normalized_filters[normalized_key] = value["equals"]
                elif "contains" in value:
                    normalized_filters[normalized_key] = value["contains"]
                elif "does_not_equal" in value:
                    normalized_filters[normalized_key] = value["does_not_equal"]
                elif "does_not_contain" in value:
                    normalized_filters[normalized_key] = value["does_not_contain"]
                else:
                    # For any other operator, just use the first value found
                    first_val = list(value.values())[0] if value else None
                    if first_val is not None:
                        normalized_filters[normalized_key] = first_val
            else:
                normalized_filters[normalized_key] = value
        action["filters"] = normalized_filters

    act = action.get("action", "")

    # ── query_projects ────────────────────────────────────────────────────────
    if act == "query_projects":
        projects = nc.list_projects(
            filters=action.get("filters"),
            limit=action.get("limit", 50),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "ascending"),
        )
        ui.print_projects(projects)

    # ── update_project ────────────────────────────────────────────────────────
    elif act == "update_project":
        name    = action.get("project_name", "")
        updates = action.get("updates", {})
        project = nc.find_project(name)
        if not project:
            ui.error(f"Project not found: {name!r}")
            return
        ui.matched("project", project.get("Project", name))
        result = nc.update_project(project["_id"], updates, relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Updated: {', '.join(result['updated'])}")
            if result.get("skipped"):
                ui.warn(f"Skipped: {result['skipped']}")

    # ── create_project ────────────────────────────────────────────────────────
    elif act == "create_project":
        result = nc.create_project(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Project created", url=result["url"])

    # ── query_tasks ───────────────────────────────────────────────────────────
    elif act == "query_tasks":
        tasks = nc.list_tasks(
            filters=action.get("filters"),
            limit=action.get("limit", 20),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "ascending"),
        )
        ui.print_tasks(tasks)

    # ── create_task ───────────────────────────────────────────────────────────
    elif act == "create_task":
        result = nc.create_task(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Task created", url=result["url"])
            if result.get("skipped"):
                ui.warn(f"Skipped: {result['skipped']}")

    # ── complete_task ─────────────────────────────────────────────────────────
    elif act == "complete_task":
        name = action.get("task_name", "")
        task = nc.find_task(name)
        if not task:
            ui.error(f"Task not found: {name!r}")
            return
        ui.matched("task", task.get("Task", name))
        nc.complete_task(task["_id"])
        ui.success("Task marked done")

    # ── update_task ───────────────────────────────────────────────────────────
    elif act == "update_task":
        name = action.get("task_name", "")
        task = nc.find_task(name)
        if not task:
            ui.error(f"Task not found: {name!r}")
            return
        ui.matched("task", task.get("Task", name))
        result = nc.update_task(task["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Updated: {', '.join(result['updated'])}")

    # ── add_daily_log ─────────────────────────────────────────────────────────
    elif act == "add_daily_log":
        result = nc.add_daily_log(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Daily log entry created", url=result["url"])

    # ── update_daily_log ──────────────────────────────────────────────────────
    elif act == "update_daily_log":
        today_log = nc.get_today_log()
        if not today_log:
            ui.error("No daily log entry for today. Create one first:")
            ui.info('  python agent.py "add daily log for today"')
            return
        result = nc.update_daily_log(today_log["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Today's log updated: {', '.join(result['updated'])}")

    # ── query_daily_log ───────────────────────────────────────────────────────
    elif act == "query_daily_log":
        logs = nc.list_daily_logs(
            limit=action.get("limit", 7),
            filters=action.get("filters"),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_logs(logs)

    # ── log_study_session ─────────────────────────────────────────────────────
    elif act == "log_study_session":
        result = nc.log_study_session(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Study session logged", url=result["url"])

    # ── query_study_sessions ──────────────────────────────────────────────────
    elif act == "query_study_sessions":
        sessions = nc.list_study_sessions(
            limit=action.get("limit", 7),
            filters=action.get("filters"),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_sessions(sessions)

    # ── log_issue ─────────────────────────────────────────────────────────────
    elif act == "log_issue":
        result = nc.log_issue(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Issue logged", url=result["url"])

    # ── query_issues ──────────────────────────────────────────────────────────
    elif act == "query_issues":
        issues = nc.list_issues(
            open_only=True,
            filters=action.get("filters"),
            limit=action.get("limit", 50),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_issues(issues)

    # ── add_idea ──────────────────────────────────────────────────────────────
    elif act == "add_idea":
        result = nc.add_idea(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Idea captured", url=result["url"])

    # ── query_engagements ─────────────────────────────────────────────────────
    elif act == "query_engagements":
        engagements = nc.list_engagements(
            active_only=True,
            filters=action.get("filters"),
            limit=action.get("limit", 50),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_engagements(engagements)

    # ── update_issue ─────────────────────────────────────────────────────────
    elif act == "update_issue":
        name = action.get("issue_name", "")
        issue = nc.find_issue(name)
        if not issue:
            ui.error(f"Issue not found: {name!r}")
            return
        ui.matched("issue", issue.get("Issue", name))
        result = nc.update_issue(issue["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Issue updated: {', '.join(result['updated'])}")

    # ── query_ideas ──────────────────────────────────────────────────────────
    elif act == "query_ideas":
        ideas = nc.list_ideas(
            filters=action.get("filters"),
            limit=action.get("limit", 20),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_generic_list(ideas, title="Ideas")

    # ── update_idea ──────────────────────────────────────────────────────────
    elif act == "update_idea":
        name = action.get("idea_name", "")
        idea = nc.find_idea(name)
        if not idea:
            ui.error(f"Idea not found: {name!r}")
            return
        ui.matched("idea", idea.get("Idea", name))
        result = nc.update_idea(idea["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Idea updated: {', '.join(result['updated'])}")

    # ── log_gym_session ──────────────────────────────────────────────────────
    elif act == "log_gym_session":
        result = nc.log_gym_session(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Gym session logged", url=result["url"])

    # ── query_gym_sessions ───────────────────────────────────────────────────
    elif act == "query_gym_sessions":
        sessions = nc.list_gym_sessions(
            filters=action.get("filters"),
            limit=action.get("limit", 10),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_gym_sessions(sessions)

    # ── query_gym_exercises ──────────────────────────────────────────────────
    elif act == "query_gym_exercises":
        exercises = nc.list_gym_exercises(
            filters=action.get("filters"),
            limit=action.get("limit", 50),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "ascending"),
        )
        ui.print_gym_exercises(exercises)

    # ── log_swimming ─────────────────────────────────────────────────────────
    elif act == "log_swimming":
        result = nc.log_swimming(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Swimming session logged", url=result["url"])

    # ── query_swimming ───────────────────────────────────────────────────────
    elif act == "query_swimming":
        sessions = nc.list_swimming(
            filters=action.get("filters"),
            limit=action.get("limit", 10),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_swimming(sessions)

    # ── log_identity ─────────────────────────────────────────────────────────
    elif act == "log_identity":
        result = nc.log_identity(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Identity log entry created", url=result["url"])

    # ── query_identity_log ───────────────────────────────────────────────────
    elif act == "query_identity_log":
        entries = nc.list_identity_log(
            filters=action.get("filters"),
            limit=action.get("limit", 10),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_identity_log(entries)

    # ── create_archetype ─────────────────────────────────────────────────────
    elif act == "create_archetype":
        result = nc.create_archetype(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Archetype created", url=result["url"])

    # ── update_archetype ─────────────────────────────────────────────────────
    elif act == "update_archetype":
        name = action.get("archetype_name", "")
        arch = nc.find_archetype(name)
        if not arch:
            ui.error(f"Archetype not found: {name!r}")
            return
        ui.matched("archetype", arch.get("Archetype", name))
        result = nc.update_archetype(arch["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Archetype updated: {', '.join(result['updated'])}")

    # ── query_archetypes ─────────────────────────────────────────────────────
    elif act == "query_archetypes":
        archetypes = nc.list_archetypes(
            filters=action.get("filters"),
            limit=action.get("limit", 20),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_archetypes(archetypes)

    # ── log_meal ─────────────────────────────────────────────────────────────
    elif act == "log_meal":
        result = nc.log_meal(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Meal logged", url=result["url"])

    # ── update_meal ──────────────────────────────────────────────────────────
    elif act == "update_meal":
        name = action.get("meal_name", "")
        meal = nc.find_meal(name)
        if not meal:
            ui.error(f"Meal not found: {name!r}")
            return
        ui.matched("meal", meal.get("Meal", name))
        result = nc.update_meal(meal["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Meal updated: {', '.join(result['updated'])}")

    # ── query_meals ──────────────────────────────────────────────────────────
    elif act == "query_meals":
        meals = nc.list_meals(
            filters=action.get("filters"),
            limit=action.get("limit", 20),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_meals(meals)

    # ── create_topic ─────────────────────────────────────────────────────────
    elif act == "create_topic":
        result = nc.create_topic(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Topic created", url=result["url"])

    # ── update_topic ─────────────────────────────────────────────────────────
    elif act == "update_topic":
        name = action.get("topic_name", "")
        topic = nc.find_topic(name)
        if not topic:
            ui.error(f"Topic not found: {name!r}")
            return
        ui.matched("topic", topic.get("Topic", name))
        result = nc.update_topic(topic["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Topic updated: {', '.join(result['updated'])}")

    # ── query_topics ─────────────────────────────────────────────────────────
    elif act == "query_topics":
        topics = nc.list_topics(
            filters=action.get("filters"),
            limit=action.get("limit", 50),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "ascending"),
        )
        ui.print_topics(topics)

    # ── log_problem ──────────────────────────────────────────────────────────
    elif act == "log_problem":
        result = nc.log_problem(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Problem logged", url=result["url"])

    # ── update_problem ───────────────────────────────────────────────────────
    elif act == "update_problem":
        name = action.get("problem_name", "")
        prob = nc.find_problem(name)
        if not prob:
            ui.error(f"Problem not found: {name!r}")
            return
        ui.matched("problem", prob.get("Problem Name", name))
        result = nc.update_problem(prob["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Problem updated: {', '.join(result['updated'])}")

    # ── query_problems ───────────────────────────────────────────────────────
    elif act == "query_problems":
        problems = nc.list_problems(
            filters=action.get("filters"),
            limit=action.get("limit", 20),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "ascending"),
        )
        ui.print_problems(problems)

    # ── create_deliverable ──────────────────────────────────────────────────
    elif act == "create_deliverable":
        result = nc.create_deliverable(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Deliverable created", url=result["url"])

    # ── update_deliverable ─────────────────────────────────────────────────
    elif act == "update_deliverable":
        name = action.get("deliverable_name", "")
        item = nc.find_deliverable(name)
        if not item:
            ui.error(f"Deliverable not found: {name!r}")
            return
        ui.matched("deliverable", item.get("Deliverable", name))
        result = nc.update_deliverable(item["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Deliverable updated: {', '.join(result['updated'])}")

    # ── query_deliverables ─────────────────────────────────────────────────
    elif act == "query_deliverables":
        items = nc.list_deliverables(
            filters=action.get("filters"),
            limit=action.get("limit", 20),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "ascending"),
        )
        ui.print_generic_list(items, title="Deliverables")

    # ── create_training_program ────────────────────────────────────────────
    elif act == "create_training_program":
        result = nc.create_training_program(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Training program created", url=result["url"])

    # ── update_training_program ────────────────────────────────────────────
    elif act == "update_training_program":
        name = action.get("training_program_name", "")
        item = nc.find_training_program(name)
        if not item:
            ui.error(f"Training program not found: {name!r}")
            return
        ui.matched("training program", item.get("Program Name", name))
        result = nc.update_training_program(item["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Training program updated: {', '.join(result['updated'])}")

    # ── query_training_programs ────────────────────────────────────────────
    elif act == "query_training_programs":
        items = nc.list_training_programs(
            filters=action.get("filters"),
            limit=action.get("limit", 20),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "descending"),
        )
        ui.print_generic_list(items, title="Training Programs")

    # ── create_tech_module ─────────────────────────────────────────────────
    elif act == "create_tech_module":
        result = nc.create_tech_module(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Tech module created", url=result["url"])

    # ── update_tech_module ─────────────────────────────────────────────────
    elif act == "update_tech_module":
        name = action.get("tech_module_name", "")
        item = nc.find_tech_module(name)
        if not item:
            ui.error(f"Tech module not found: {name!r}")
            return
        ui.matched("tech module", item.get("Module", name))
        result = nc.update_tech_module(item["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Tech module updated: {', '.join(result['updated'])}")

    # ── query_tech_modules ─────────────────────────────────────────────────
    elif act == "query_tech_modules":
        items = nc.list_tech_modules(
            filters=action.get("filters"),
            limit=action.get("limit", 50),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "ascending"),
        )
        ui.print_generic_list(items, title="Tech Modules")

    # ── create_positioning_asset ───────────────────────────────────────────
    elif act == "create_positioning_asset":
        result = nc.create_positioning_asset(action.get("fields", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success("Positioning asset created", url=result["url"])

    # ── update_positioning_asset ───────────────────────────────────────────
    elif act == "update_positioning_asset":
        name = action.get("positioning_asset_name", "")
        item = nc.find_positioning_asset(name)
        if not item:
            ui.error(f"Positioning asset not found: {name!r}")
            return
        ui.matched("positioning asset", item.get("Asset Name", name))
        result = nc.update_positioning_asset(item["_id"], action.get("updates", {}), relations=action.get("_relations"))
        if "error" in result:
            ui.error(result["error"])
        else:
            ui.success(f"Positioning asset updated: {', '.join(result['updated'])}")

    # ── query_positioning_assets ───────────────────────────────────────────
    elif act == "query_positioning_assets":
        items = nc.list_positioning_assets(
            filters=action.get("filters"),
            limit=action.get("limit", 20),
            sort_prop=action.get("sort_by"),
            sort_dir=action.get("sort_dir", "ascending"),
        )
        ui.print_generic_list(items, title="Positioning Assets")

    # ── workspace_status ──────────────────────────────────────────────────────
    elif act == "workspace_status":
        _print_workspace_status()

    # ── capabilities ──────────────────────────────────────────────────────────
    elif act == "capabilities":
        _print_capabilities()

    # ── suggest ───────────────────────────────────────────────────────────────
    elif act == "suggest":
        _run_suggest(action.get("_command", ""))

    # ── patch_self ────────────────────────────────────────────────────────────
    elif act == "patch_self":
        import self_patch
        self_patch.handle(action)

    # ── update_context ────────────────────────────────────────────────────────
    elif act == "update_context":
        fact = action.get("fact") or ""
        # Legacy fallback: old LLMs may still return {"updates": {"key": "value"}}
        if not fact and action.get("updates"):
            fact = "; ".join(f"{k}: {v}" for k, v in action["updates"].items())
        _update_context(fact)

    # ── unknown ───────────────────────────────────────────────────────────────
    else:
        ui.error(f"Unknown action: {act!r}")
        ui.info(json.dumps(action, indent=2))


def _run_suggest(command: str) -> str:
    """Read workspace data then do a second plain-text LLM call. Returns the suggestion text."""
    """Read-only: fetch live workspace data then do a second LLM call for a plain-text suggestion."""
    import notion_ops as nc
    from llm import generate_suggestion

    with ui.spinner("Reading your workspace..."):
        p0_projects      = nc.list_projects(filters={"Priority": "P0 \u00b7 Now"})
        building         = nc.list_projects(filters={"Status": "Building"})
        in_progress      = nc.list_tasks(filters={"Status": "In progress"})
        next_tasks       = nc.list_tasks(filters={"Status": "Next"})
        today_log        = nc.get_today_log()
        open_issues      = nc.list_issues(open_only=True)
        recent_sessions  = nc.list_study_sessions(limit=3)

    # Streaming replaces the "Synthesising plan..." spinner —
    # tokens appear immediately as the LLM writes them.
    ui.console.print("[dim]  synthesising...[/]")
    suggestion = generate_suggestion(
            p0_projects      = p0_projects,
            building         = building,
            next_tasks       = next_tasks,
            in_progress_tasks= in_progress,
            today_log        = today_log,
            open_issues      = open_issues,
            recent_sessions  = recent_sessions,
            command          = command or "what should I work on next?",
        )

    # generate_suggestion already streamed the text — no panel needed.
    return suggestion


def _update_context(fact: str) -> None:
    """
    Append a timestamped fact to the ## Memory Log section of context.md.

    Format: - [YYYY-MM-DD] <natural-language sentence>

    The section is created on first use. All facts accumulate there, separate
    from the hand-written personality/priority content above.
    """
    ctx_file = Path(__file__).parent / "context.md"
    if not ctx_file.exists():
        ui.error("context.md not found — cannot update context.")
        return

    fact = (fact or "").strip()
    if not fact:
        ui.error("Nothing to remember — LLM returned an empty fact.")
        return

    today = date.today().isoformat()
    entry = f"- [{today}] {fact}"

    text = ctx_file.read_text()
    SECTION = "## Memory Log"

    if SECTION in text:
        # Append a new bullet under the existing section
        new_text = text.rstrip() + "\n" + entry + "\n"
    else:
        # First time: add the section header then the bullet
        new_text = text.rstrip() + f"\n\n{SECTION}\n{entry}\n"

    ctx_file.write_text(new_text)
    ui.success(f"Remembered: {fact}")

    # Show last 5 memory log bullets so the user can see what the agent knows
    log_lines = [l for l in new_text.splitlines() if l.strip().startswith("- [")]
    if log_lines:
        ui.console.print()
        ui.info(f"  Memory log ({len(log_lines)} entries):")
        for line in log_lines[-5:]:
            ui.console.print(f"  [dim]{line}[/]")
        if len(log_lines) > 5:
            ui.info(f"  … and {len(log_lines) - 5} older entries in context.md")


def _print_capabilities() -> None:
    """Print a rich overview of everything the agent can do — no API calls needed."""
    from rich.table import Table

    ui.rule("What notion-agent can do for you")

    # ── Read actions ──
    read_tbl = Table(show_header=True, header_style="bold cyan", box=None, padding=(0, 2))
    read_tbl.add_column("Command (example)", style="white")
    read_tbl.add_column("What happens", style="dim")
    for row in [
        ('"show all P0 projects"',            "List / filter projects by status, priority, domain"),
        ('"show open tasks"',                 "List / filter tasks by status, area, priority"),
        ('"show recent logs"',                "Show last 7 daily log entries"),
        ('"show recent study sessions"',      "Show last 7 study sessions"),
        ('"show open issues"',                "List open bugs / issues"),
        ('"show ideas"',                      "List ideas, filter by area/status"),
        ('"show active engagements"',         "List active tutoring / freelance engagements"),
        ('"show gym sessions"',               "Recent gym workouts"),
        ('"show gym exercises"',              "Exercise library (muscle, equipment, difficulty)"),
        ('"show swimming sessions"',          "Recent swimming sessions"),
        ('"show identity log"',               "Identity state entries"),
        ('"show archetypes"',                 "Archetype tracker entries"),
        ('"show meals"',                      "Food planner entries"),
        ('"show topics"',                     "Knowledge topics + mastery levels"),
        ('"show problems"',                   "Problem practice log (leetcode etc.)"),
        ('"workspace status"',                "Full dashboard: active projects + tasks + today's log"),
        ('"what should I work on next?"',     "Read workspace → AI synthesises a prioritised plan"),
    ]:
        read_tbl.add_row(*row)

    ui.console.print()
    ui.console.print("  [bold]READ  (no confirmation needed)[/]")
    ui.console.print(read_tbl)

    # ── Write actions ──
    write_tbl = Table(show_header=True, header_style="bold yellow", box=None, padding=(0, 2))
    write_tbl.add_column("Command (example)", style="white")
    write_tbl.add_column("What happens", style="dim")
    for row in [
        ('"update financial_ml_lab status to Polish"',        "Update any field on a project"),
        ('"create project: quant-backtest, domain AI/Quant"', "Create a new project page"),
        ('"add task: write README, area Projects, due Apr 1"',"Create a task"),
        ('"complete task: fix regression bug"',               "Mark a task done"),
        ('"update task: write README, priority P1"',          "Update any field on a task"),
        ('"add daily log: deep work, energy 4, sleep 7.5"',   "Create today's log entry"),
        ('"update todays log energy to 5"',                   "Update today's existing log entry"),
        ('"log study session: ML, deep, 90 min"',             "Log a study session"),
        ('"log issue: data.py crashes, severity S2"',         "Log a bug / issue"),
        ('"update issue: data.py crash, status Resolved"',    "Update an issue"),
        ('"add idea: CLI dashboard, area Projects"',          "Capture an idea"),
        ('"update idea: CLI dashboard, status In Progress"',  "Update an idea"),
        ('"log gym session: Push, 60 min"',                   "Log a gym workout"),
        ('"log swimming: 30 laps, freestyle, 45 min"',        "Log a swim session"),
        ('"log identity: Focused Builder, active"',           "Log identity state"),
        ('"create archetype: The Scholar"',                    "Create archetype entry"),
        ('"log meal: chicken rice, lunch, 600 cal"',           "Log a meal"),
        ('"create topic: Graph Theory, mastery Beginner"',     "Create knowledge topic"),
        ('"log problem: Two Sum, Easy, leetcode"',             "Log problem practice"),
        ('"remember that I finished the eval pipeline"',      "Append a fact to agent memory"),
    ]:
        write_tbl.add_row(*row)

    ui.console.print()
    ui.console.print("  [bold]WRITE  (shows preview → asks y/n before touching Notion)[/]")
    ui.console.print(write_tbl)

    # ── Chat mode ──
    ui.console.print()
    ui.console.print("  [bold]CLI FLAGS[/]")
    flags = [
        ("python agent.py --chat",    "Interactive multi-turn session (follow-up messages work)"),
        ("python agent.py --status",  "Workspace dashboard: projects + tasks + today"),
        ("python agent.py --refresh", "Force-rebuild workspace cache from Notion"),
        ("python agent.py --history", "Show last 20 commands and their outcome"),
    ]
    for cmd, desc in flags:
        ui.console.print(f"  [cyan]{cmd}[/]  [dim]{desc}[/]")

    ui.console.print()
    ui.console.print("  [bold]INSIDE --chat[/]  [dim]/status  /refresh  /history  /exit[/]")

    # ── Databases ──
    ui.console.print()
    ui.console.print("  [bold]CONNECTED DATABASES (16)[/]")
    dbs = [
        ("✅", "Projects, Tasks, Daily Log, Study Sessions, Issues, Ideas, Engagements"),
        ("✅", "Gym Sessions, Gym Exercises, Swimming, Identity Log, Archetypes"),
        ("✅", "Food Planner, Topics, Problem Practice"),
        ("⬜", "Investments (schema unknown)"),
    ]
    for icon, names in dbs:
        ui.console.print(f"  {icon}  [dim]{names}[/]")
    ui.console.print()


def _print_workspace_status() -> None:
    import notion_ops as nc

    with ui.spinner("Loading workspace status..."):
        projects = nc.list_projects(filters={"Status": "Building"})
        if not projects:
            projects = nc.list_projects(filters={"Priority": "P0 \u00b7 Now"})
        projects = projects[:8]
        tasks    = nc.list_tasks()[:10]
        log      = nc.get_today_log()

    ui.rule("Active Projects")
    ui.print_projects(projects)

    ui.rule("Open Tasks")
    ui.print_tasks(tasks)

    ui.rule("Today's Log")
    if log:
        ui.print_log_inline(log)
    else:
        ui.info("  No entry yet for today.")
    ui.console.print()


# ── Chat / REPL mode ───────────────────────────────────────────────────────────

def chat_mode() -> None:
    """
    Interactive multi-turn session.
    - Workspace is loaded ONCE at startup (faster after the first command).
    - Full conversation history is sent to Ollama each turn, so follow-ups
      like "actually make that 120 mins" or "change the priority to P1" work.
    - History is capped at 20 messages to avoid context window overflow.
    - Slash commands: /status  /refresh  /history  /exit
    """
    from llm import parse_command_with_history
    import llm as llm_module
    from config import OLLAMA_MODEL
    import notion_ops  # noqa: ensure token loaded

    # ── Load workspace once ────────────────────────────────────────────────────
    try:
        import workspace as ws
        with ui.spinner("Loading workspace..."):
            snapshot = ws.load()
        workspace_ctx = ws.format_for_prompt(snapshot)
    except Exception as e:
        ui.warn(f"Workspace unavailable ({e}). Continuing without context.")
        workspace_ctx = ""

    import memory

    history: list[dict] = []   # Ollama message dicts {"role": ..., "content": ...}

    ui.chat_header(OLLAMA_MODEL)

    while True:
        # ── Get input ─────────────────────────────────────────────────────────
        try:
            command = ui.chat_input()
        except (EOFError, KeyboardInterrupt):
            ui.console.print("\n[dim]Goodbye.[/]")
            break

        if not command:
            continue

        # ── Slash commands and fast-path queries (no LLM call) ────────────────
        if command in ("/exit", "/quit", "exit", "quit"):
            ui.console.print("[dim]Goodbye.[/]")
            break

        if command == "/status":
            _print_workspace_status()
            continue

        if command == "/refresh":
            try:
                with ui.spinner("Refreshing workspace..."):
                    snapshot = ws.load(force=True)
                workspace_ctx = ws.format_for_prompt(snapshot)
                ui.success("Workspace refreshed.")
            except Exception as e:
                ui.error(f"Refresh failed: {e}")
            continue

        if command == "/history":
            memory.show_history()
            continue

        if llm_module.is_capabilities_query(command):
            _print_capabilities()
            continue

        # ── Parse via LLM (with history) — replay cache checked first ─────────
        examples   = memory.load_recent()
        memory_ctx = memory.format_for_prompt(examples)

        t_llm_start = time.time()
        action: dict | None = None

        # Only attempt replay on exact matches in chat mode (near-exact is risky
        # for follow-up commands like "change that" which could false-positive)
        if not history:  # only on first turn; history implies conversational context
            cached_entry = memory.find_replay(command)
            if cached_entry:
                cached_action = cached_entry["action"]
                is_read = cached_action.get("action", "") not in WRITE_ACTIONS
                ui.print_replay_preview(cached_action, cached_entry["cmd"])
                if is_read:
                    ui.info("  replaying automatically")
                    action = cached_action
                else:
                    try:
                        ans = ui.console.input(
                            "[bold]Replay cached action?[/] [dim](y/n)[/] → "
                        ).strip().lower()
                    except (EOFError, KeyboardInterrupt):
                        ans = "n"
                    if ans in ("y", "yes"):
                        action = cached_action

        try:
            if action is None:
                action = parse_command_with_history(history, command, workspace_ctx, memory_ctx)
        except Exception as e:
            ui.error(str(e))
            continue
        t_llm_end = time.time()

        action["_command"] = command
        act = action.get("action", "")

        _multi_words = (" and ", " then ", " also ", " plus ", " after that")
        if any(w in command.lower() for w in _multi_words):
            ui.info(
                "[dim]Multi-step request — handling the primary action first. "
                "Ask for the next step in your next message.[/]"
            )

        ui.print_action(action)

        # ── Confirmation gate ──────────────────────────────────────────────────
        if act in CREATE_ACTIONS:
            db_key, schema, title_field, auto_date = ACTION_REGISTRY[act]
            fill_result = ui.interactive_fill(
                action_label=ui._WRITE_LABELS.get(act, act),
                schema=schema, db_key=db_key, title_field=title_field,
                prefilled=action.get("fields", {}),
                auto_date=auto_date,
                select_options=SELECT_OPTIONS,
                relation_fields=RELATION_FIELDS.get(db_key),
            )
            if fill_result is None:
                history.append({"role": "user",      "content": command})
                history.append({"role": "assistant",  "content": json.dumps({k: v for k, v in action.items() if k != "_command"})})
                history.append({"role": "user",       "content": "[The user rejected this action. It was NOT performed.]"})
                ui.info("Aborted — nothing written.")
                ui.chat_timing(t_llm_end - t_llm_start)
                continue
            action["fields"], action["_relations"] = fill_result
        elif act in WRITE_ACTIONS:
            has_scalar = bool(action.get("updates") or action.get("fact") or act == "complete_task")
            has_rels = bool(action.get("link_relations"))

            # Scalar confirm (skip if only relation links requested)
            if has_scalar:
                if not ui.confirm(action):
                    history.append({"role": "user",      "content": command})
                    history.append({"role": "assistant",  "content": json.dumps({k: v for k, v in action.items() if k != "_command"})})
                    history.append({"role": "user",       "content": "[The user rejected this action. It was NOT performed.]"})
                    ui.info("Aborted — nothing written.")
                    ui.chat_timing(t_llm_end - t_llm_start)
                    continue

            # Relation picker (if link_relations present)
            if has_rels:
                db_key = UPDATE_REGISTRY.get(act)
                if db_key:
                    available = RELATION_FIELDS.get(db_key, {})
                    requested = action["link_relations"]
                    show = {k: v for k, v in available.items() if k in requested}
                    if show:
                        rels = ui.interactive_relation_pick(
                            action_label=ui._WRITE_LABELS.get(act, act),
                            relation_fields=show,
                        )
                        if rels is None:
                            history.append({"role": "user",      "content": command})
                            history.append({"role": "assistant",  "content": json.dumps({k: v for k, v in action.items() if k != "_command"})})
                            history.append({"role": "user",       "content": "[The user rejected this action. It was NOT performed.]"})
                            ui.info("Aborted — nothing written.")
                            ui.chat_timing(t_llm_end - t_llm_start)
                            continue
                        action["_relations"] = rels

            # If no scalar updates and no relations were picked, nothing to do
            if not has_scalar and not action.get("_relations"):
                ui.info("No changes to make.")
                ui.chat_timing(t_llm_end - t_llm_start)
                continue

        # ── Dispatch ───────────────────────────────────────────────────────────
        t_notion_start = time.time()
        notion_elapsed: float | None = None

        try:
            if act == "suggest":
                suggestion = _run_suggest(command)
                # Add the actual suggestion text to history (not JSON) so
                # the LLM understands "do the first one" on the next turn
                history.append({"role": "user",     "content": command})
                history.append({"role": "assistant", "content": suggestion})
                ui.chat_timing(t_llm_end - t_llm_start)
                continue

            elif act in {"workspace_status"}:
                dispatch(action)

            else:
                with ui.spinner("Talking to Notion..."):
                    dispatch(action)
                notion_elapsed = time.time() - t_notion_start

            # ── Save to memory + update history ───────────────────────────────
            clean_action = {k: v for k, v in action.items() if k != "_command"}
            memory.save(command, clean_action, success=True)

            history.append({"role": "user",     "content": command})
            history.append({"role": "assistant", "content": json.dumps(clean_action)})

            # Invalidate workspace cache on writes
            if act in WRITE_ACTIONS:
                cache_file = Path(".cache/workspace.json")
                if cache_file.exists():
                    data = json.loads(cache_file.read_text())
                    data["_updated_at"] = 0
                    cache_file.write_text(json.dumps(data))

        except Exception as e:
            clean_action = {k: v for k, v in action.items() if k != "_command"}
            memory.save(command, clean_action, success=False)
            ui.error(str(e))

        ui.chat_timing(t_llm_end - t_llm_start, notion_elapsed)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    args = sys.argv[1:]

    if not args:
        ui.console.print(__doc__, highlight=False)
        sys.exit(0)

    # ── Special flags (no LLM call needed) ────────────────────────────────────
    if args[0] == "--chat":
        chat_mode()
        return

    if args[0] == "--status":
        import notion_ops  # noqa: ensure token loaded
        _print_workspace_status()
        return

    if args[0] == "--history":
        import memory
        memory.show_history()
        return

    if args[0] == "--refresh":
        with ui.spinner("Refreshing workspace cache..."):
            import workspace
            workspace.load(force=True)
        ui.success("Workspace cache refreshed.")
        return

    # ── Normal command flow ────────────────────────────────────────────────────
    command = " ".join(args)

    # Fast-path: capability queries need no LLM or Notion call
    from llm import is_capabilities_query
    if is_capabilities_query(command):
        _print_capabilities()
        return

    t_start = time.time()

    # 1. Load workspace context
    try:
        import workspace
        with ui.spinner("Loading workspace..."):
            snapshot = workspace.load()
        workspace_ctx = workspace.format_for_prompt(snapshot)
    except Exception as e:
        ui.warn(f"Workspace cache unavailable ({e}). Continuing without context.")
        workspace_ctx = ""
    t_workspace = time.time()

    # 2. Load recent command memory (fast — no spinner)
    import memory
    examples   = memory.load_recent()
    memory_ctx = memory.format_for_prompt(examples)

    # 3a. Replay cache — skip LLM entirely if this command was seen before
    from llm import parse_command
    cached_entry = memory.find_replay(command)
    action: dict | None = None

    if cached_entry:
        cached_action = cached_entry["action"]
        ui.print_replay_preview(cached_action, cached_entry["cmd"])
        is_read = cached_action.get("action", "") not in WRITE_ACTIONS
        if is_read:
            ui.info("  read action — replaying automatically")
            action = cached_action
        else:
            try:
                ans = ui.console.input(
                    "[bold]Replay cached action?[/] [dim](y/n — n calls LLM)[/] → "
                ).strip().lower()
            except (EOFError, KeyboardInterrupt):
                ans = "n"
            if ans in ("y", "yes"):
                action = cached_action

    # 3b. LLM parse (streaming — tokens appear as they arrive, no spinner)
    if action is None:
        action = parse_command(command, workspace_ctx, memory_ctx)

    t_llm = time.time()

    # Stash the original command so suggest handler can use it
    action["_command"] = command

    # If the user's command had an "and" / multi-intent, only the first action
    # was executed.  Let them know so they can ask for the second part.
    _multi_words = (" and ", " then ", " also ", " plus ", " after that")
    if any(w in command.lower() for w in _multi_words):
        ui.info(
            "[dim]Multi-step request detected — handling the primary action first. "
            "Ask for the next step separately.[/]"
        )

    ui.print_action(action)

    # 4. Confirmation gate — create actions get interactive fill, others get y/n
    act_name = action.get("action", "")
    if act_name in CREATE_ACTIONS:
        db_key, schema, title_field, auto_date = ACTION_REGISTRY[act_name]
        result = ui.interactive_fill(
            action_label=ui._WRITE_LABELS.get(act_name, act_name),
            schema=schema, db_key=db_key, title_field=title_field,
            prefilled=action.get("fields", {}),
            auto_date=auto_date,
            select_options=SELECT_OPTIONS,
            relation_fields=RELATION_FIELDS.get(db_key),
        )
        if result is None:
            ui.info("Aborted — nothing was written to Notion.")
            ui.print_timing({
                "workspace": t_workspace - t_start,
                "llm":       t_llm - t_workspace,
                "total":     time.time() - t_start,
            })
            return
        action["fields"], action["_relations"] = result
    elif act_name in WRITE_ACTIONS:
        has_scalar = bool(action.get("updates") or action.get("fact") or act_name == "complete_task")
        has_rels = bool(action.get("link_relations"))

        # Scalar confirm (skip if only relation links requested)
        if has_scalar:
            if not ui.confirm(action):
                ui.info("Aborted — nothing was written to Notion.")
                ui.print_timing({
                    "workspace": t_workspace - t_start,
                    "llm":       t_llm - t_workspace,
                    "total":     time.time() - t_start,
                })
                return

        # Relation picker (if link_relations present)
        if has_rels:
            db_key = UPDATE_REGISTRY.get(act_name)
            if db_key:
                available = RELATION_FIELDS.get(db_key, {})
                requested = action["link_relations"]
                show = {k: v for k, v in available.items() if k in requested}
                if show:
                    rels = ui.interactive_relation_pick(
                        action_label=ui._WRITE_LABELS.get(act_name, act_name),
                        relation_fields=show,
                    )
                    if rels is None:
                        ui.info("Aborted — nothing was written to Notion.")
                        ui.print_timing({
                            "workspace": t_workspace - t_start,
                            "llm":       t_llm - t_workspace,
                            "total":     time.time() - t_start,
                        })
                        return
                    action["_relations"] = rels

        # If no scalar updates and no relations were picked, nothing to do
        if not has_scalar and not action.get("_relations"):
            ui.info("No changes to make.")
            ui.print_timing({
                "workspace": t_workspace - t_start,
                "llm":       t_llm - t_workspace,
                "total":     time.time() - t_start,
            })
            return

    # 5. Dispatch to Notion
    # suggest / workspace_status / patch_self manage their own spinners — don't nest
    _self_managed = {"suggest", "workspace_status", "patch_self"}
    try:
        if action.get("action") in _self_managed:
            dispatch(action)
        else:
            with ui.spinner("Talking to Notion..."):
                dispatch(action)
        t_notion = time.time()

        # 6. Save to memory on success (skip internal _command key)
        clean_action = {k: v for k, v in action.items() if k != "_command"}
        memory.save(command, clean_action, success=True)

        # 7. Invalidate workspace cache if we wrote something
        if action.get("action") in WRITE_ACTIONS:
            cache_file = Path(".cache/workspace.json")
            if cache_file.exists():
                data = json.loads(cache_file.read_text())
                data["_updated_at"] = 0
                cache_file.write_text(json.dumps(data))

    except Exception:
        t_notion = time.time()
        clean_action = {k: v for k, v in action.items() if k != "_command"}
        memory.save(command, clean_action, success=False)
        raise

    # 8. Timing footer
    ui.print_timing({
        "workspace": t_workspace - t_start,
        "llm":       t_llm - t_workspace,
        "notion":    t_notion - t_llm,
        "total":     t_notion - t_start,
    })


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        ui.error(str(e))
        sys.exit(1)
    except ValueError as e:
        ui.error(str(e))
        sys.exit(1)
    except KeyboardInterrupt:
        ui.console.print("\n[dim]Aborted.[/]")
        sys.exit(0)
