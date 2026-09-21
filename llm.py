"""
Ollama integration with dynamic prompt building.

Improvements over v1:
  1. Schema pruning    — cheap keyword pass detects relevant DBs before the LLM call;
                         only those schema sections are injected (full schema as fallback).
  2. Streaming         — stream=True; tokens print as they arrive, accumulated for JSON parse.
  3. Context size guard — context.md is checked per-call; if >1500 approx tokens the tail
                          is kept and a one-time warning is printed (file not modified).
"""
import json
import re
import sys
from datetime import date
from pathlib import Path
import requests

from config import OLLAMA_MODEL, OLLAMA_BASE_URL

# ── context.md loading ─────────────────────────────────────────────────────────

_CONTEXT_FILE        = Path(__file__).parent / "context.md"
_CONTEXT_TOKEN_LIMIT = 1500   # ~6000 chars
_context_size_warned = False   # warn at most once per session


def _get_user_context() -> str:
    """
    Read context.md fresh on every call so that update_context() changes
    made mid-session are picked up immediately.

    If the file exceeds ~1500 tokens (len/4), truncate from the TOP —
    keeping the most recent entries at the bottom. A one-time warning is
    shown via ui.warn(). The file itself is never modified.
    """
    global _context_size_warned

    if not _CONTEXT_FILE.exists():
        return ""

    text          = _CONTEXT_FILE.read_text().strip()
    approx_tokens = len(text) // 4

    if approx_tokens <= _CONTEXT_TOKEN_LIMIT:
        return text

    # Over limit — truncate oldest content (top of file)
    if not _context_size_warned:
        _context_size_warned = True
        try:
            import ui as _ui
            _ui.warn(
                f"context.md is ~{approx_tokens} tokens "
                f"(limit {_CONTEXT_TOKEN_LIMIT}). "
                "Oldest entries truncated for this call. "
                "Prune context.md to silence this."
            )
        except Exception:
            sys.stderr.write(
                f"[warn] context.md ~{approx_tokens} tokens > {_CONTEXT_TOKEN_LIMIT}. "
                "Truncating from top.\n"
            )

    char_limit = _CONTEXT_TOKEN_LIMIT * 4
    truncated  = text[-char_limit:]
    nl         = truncated.find("\n")
    return truncated[nl + 1:] if nl > 0 else truncated


# ── Schema sections (each DB independently injectable) ─────────────────────────

_SCHEMA_SECTIONS: dict[str, str] = {
    "projects": """\
1. PROJECTS (Master)
   Writable fields:
   Project           title
   Status            select: Idea | Planned | Building | Polish | Shipped | Paused | Active | Next
   Priority          select: "P0 · Now" | "P1 · Next" | "P2 · Later" | "P3 · Backlog"
   Domain            select: AI & ML | OR/Optimization | Systems | Web Development | Data Science | Ethics & Governance | Other | MLOps | ML Evaluation | Monitoring | Portfolio | AI | Infra | AI / Quant | AI Automation / Local AI Tools
   Tier              select: Flagship | Supporting | Micro | Infra/Tooling | Meta
   Notes             rich_text
   One-liner         rich_text
   Repo/Link         url
   Last Updated      date (YYYY-MM-DD)
   Ethics flags      multi_select: Privacy | Bias | Safety | Transparency | Data Usage | Consent | Accessibility | Explainability
   Relation fields:  Engagements, Topics, Tasks, Milestones (→Deliverables), Tech Module, Positioning Assets
   \u26a0\ufe0f  "Deadline" is a computed rollup \u2014 cannot be set. Map deadline requests to "Last Updated".\
""",

    "tasks": """\
2. TASKS
   Task              title
   Status            status: Waiting | Inbox | Next | In progress | Done
   Priority          select: "P1 - Critical" | "P2 - Important" | "P3 - Nice"
   Area              multi_select: Work | Study | Projects | People | Home | Money | Body | Psych
   Time Estimate     select: "Quick (<15min)" | "Short (15-30min)" | "Medium (30-60min)" | "Long (1-2hrs)" | "Extended (>2hrs)"
   Due               date (YYYY-MM-DD)
   Notes             rich_text
   Relation fields:  Project, Engagements, Day (→Daily Log), Study Sessions, Deliverables\
""",

    "daily_log": """\
3. DAILY LOG
   Name              title (use date string, e.g. "2026-03-23")
   Date              date (YYYY-MM-DD)
   Day Type          select: Deep Work | Mixed | Light | Social | Chaos | Recovery
   Energy (1\u20135)      number 1\u20135  [NOTE: en-dash in field name]
   Sleep Hours       number
   Areas Touched     multi_select: Psych | Body | Study | Work | Money | Home | Projects | People | Infra
   Main Intent       rich_text
   Mood Snapshot     select: Up | OK | Low | Anxious | Angry | Numb
   Big 3 Done?       checkbox (true/false)
   Logged-out Time   date (YYYY-MM-DD or datetime — set to "now" at end of day)
   Relation fields:  Tasks, Study Sessions, Gym Sessions, Swimming Sessions, Identity Log, Food\
""",

    "study_sessions": """\
4. STUDY SESSIONS
   Session Title     title
   Date              date (YYYY-MM-DD)
   Session Type      select: Math | ML | Decision | Systems
   Depth Level       select: Light | Medium | Deep
   Duration          number (minutes)
   Output Produced   select: Derivation | Notes | Code | Practice
   Reflection        rich_text
   Relation fields:  Topics Covered (→Topics), Linked Tasks (→Tasks), Problem Practice, Daily Log\
""",

    "issues": """\
5. ISSUES
   Issue             title
   Status            select: Open | Doing | Fixed | "Wont Fix"
   Severity          select: "S1 (Critical)" | "S2 (High)" | "S3 (Medium)" | "S4 (Low)"
   Type              select: Bug | "Feature Request" | Regression | Performance | Docs | Question
   Notes             rich_text
   Date Reported     date
   Target Resolution date
   Relation fields:  Project, Tasks, Deliverable\
""",

    "ideas": """\
6. IDEAS INBOX
   Idea              title
   Area              select: Projects | Career | Body | Money | Relationships | "Personal Growth" | Home | Learning
   Potential Tier    select: Flagship | Supporting | Micro | Infra
   Score             number (1\u20135)
   Notes             rich_text
   Linked Project    rich_text
   Captured          date\
""",

    "engagements": """\
7. ENGAGEMENTS
   Engagement Name   title
   Status            status: Active | "On Hold" | Completed | Cancelled
   Engagement Type   select: Tutoring | "Freelance Project"
   Domain            select: Math | ML | Optimization | Mixed
   Strategic Value   select: High | Medium | Low
   Client / Student  rich_text
   Notes             rich_text
   Rate              number ($/hr)
   Hours per Week    number
   Total Revenue     number
   Output Produced   rich_text
   Start Date        date
   End Date          date\
""",

    "gym_sessions": """\
8. GYM SESSIONS
   Session           title
   Focus             select: Push | Pull | Legs | Core | "Full Body"
   Duration (mins)   number
   Energy Level      select: Low | Medium | High
   Perceived Effort  select: Easy | Moderate | Hard | "Very Hard"
   Personal Record   checkbox
   Notes             rich_text
   Date              date
   Relation fields:  Gym Exercises, Daily Log, Training Programs\
""",

    "gym_exercises": """\
9. GYM EXERCISES (read-only reference library)
   Exercise          title
   Muscle            select (e.g. Chest, Back, Legs, Shoulders, Arms, Core)
   Equipment         select
   Difficulty        select
   Sets              number
   Reps              number
   Last Weight       number
   Starting Weight   number
   Personal Record   number
   PR Date           date
   Notes             rich_text\
""",

    "swimming": """\
10. SWIMMING SESSIONS
    Session                    title
    Total Distance (meters)    number
    Freestyle Distance (meters)  number
    Backstroke Distance (meters) number
    Breaststroke Distance (meters) number
    Longest Continuous (m)     number
    Time (mins)                number
    Focus Type                 multi_select: Technique | Endurance | Speed | "Breath Control" | Recovery | Strength | Flexibility | "Race Prep"
    Energy Level               select: "Very Low" | Low | Moderate | High | Peak
    Perceived Effort           select: Easy | Moderate | Hard | "Very Hard" | Exhausting
    Breathing Difficulty       select: None | Slight | Moderate | High | "Very High"
    Fast day                   checkbox
    Notes                      rich_text
    Date                       date
    Relation fields:           Daily Log, Training Programs\
""",

    "identity_log": """\
11. IDENTITY LOG
    Entry             title
    Dominant State    select: Focused | Disciplined | Distracted | Exhausted | Reactive
    Trigger           rich_text
    Response          rich_text
    Lesson            rich_text
    Energy Level      number (1-5)
    Alignment Score   number (1-5)
    Date              date
    Relation fields:  Archetype, Daily Log\
""",

    "archetypes": """\
12. ARCHETYPE TRACKER
    Archetype Name      title
    Status              status: Emerging | Active | Balanced | Dormant
    Description         rich_text
    Strengths           rich_text
    Risks               rich_text
    Activation Triggers rich_text
    Control Strategies  rich_text
    Last Observed       date
    Relation fields:    Identity Log\
""",

    "food_planner": """\
13. FOOD PLANNER
    Meal Name           title
    Meal Type           select: Breakfast | Lunch | Dinner | Snack
    Category            select: Cutting | Maintenance | Recovery
    Calories            number
    Effort Level        select: Minimal | Simple | Cook
    Typical Time        select: Morning | Afternoon | Evening
    Fast Day Compatible checkbox
    Protein Priority    checkbox
    Go-To Meal          checkbox
    MyFitnessPal Entry  url
    Notes               rich_text
    Last Made           date
    Relation fields:    Daily Log\
""",

    "topics": """\
14. TOPICS (Knowledge Map)
    Topic             title
    Layer             select: Math | "Applied ML" | Decision | Systems
    Subdomain         select: "Linear Algebra" | Probability | Optimization | Regression | Forecasting | "Deep Learning" | "Reinforcement Learning" | "Causal Inference" | Experimentation | "Production ML" | "Data Engineering"
    Status            status: "Not Started" | Learning | Revising | "Done once" | Strong
    Mastery Level     select: "0 - No Knowledge" | "1 - Beginner" | "2 - Basic" | "3 - Intermediate" | "4 - Advanced" | "5 - Expert"
    Priority          select: High | Medium | Low
    Resources         url
    Notes             rich_text
    Relation fields:  Study Sessions, Problem Practice, Projects (Master) (→Projects)
    ⚠️  "Last Studied" and "Total Hours" are rollups — read-only.\
""",

    "problem_practice": """\
15. PROBLEM PRACTICE
    Problem Name      title
    Difficulty        select: Easy | Medium | Hard
    Source            select: LeetCode | Textbook | Custom | "Project-driven"
    Solved?           select: Yes | Partial | No
    Mistake Type      select: Conceptual | Implementation | Careless
    Time Taken        number (minutes)
    Solution Notes    rich_text
    Revisit Date      date
    Relation fields:  Topic (→Topics), Linked Project (→Projects), Study Sessions\
""",

    "deliverables": """\
16. DELIVERABLES
    Deliverable       title
    Status            status: "Not started" | "In progress" | Done | Blocked
    Type              select: MVP | Demo | "Write-up" | Refactor | Release | Experiment | Doc
    Owner             select: Me | "Team Member" | Manager | Client | "External Partner" | Unassigned | rj
    Definition of Done  rich_text
    Notes             rich_text
    Artifacts/Links   url
    Relation fields:  Project, Tasks, Dependencies (→Deliverables), Positioning Assets
    ⚠️  "Due" is a rollup — read-only.\
""",

    "training_programs": """\
17. TRAINING PROGRAMS
    Program Name      title
    Status            status: "Not Started" | "In Progress" | Paused | Completed
    Focus             select: Strength | Cardio | Flexibility | "Weight Loss" | "Muscle Building" | Endurance | Mobility | Power | Hybrid | Cutting
    Duration Weeks    number
    Start Date        date
    End Date          date
    Goal              rich_text
    Notes             rich_text
    Relation fields:  Gym Sessions, Swimming Sessions\
""",

    "tech_modules": """\
18. TECH MODULES
    Module            title
    Status            status: Idea | Active | Stable | Deprecated
    Category          select: Template | Library | Service | CLI | Notebook | Docs | Script
    Stack             multi_select: Python | JavaScript | C++ | Java | React | Node.js | TensorFlow | SQL | Git | pandas | scikit-learn | NumPy | SciPy | pytest | Typer | ...
    Testing Level     select: None | Minimal | Basic | Good | Solid | Comprehensive
    Interface         rich_text
    Documentation     url
    Repo / Path       url
    Notes             rich_text
    Last Updated      date
    Relation fields:  Projects, Dependencies (→Tech Modules)\
""",

    "positioning_assets": """\
19. POSITIONING ASSETS
    Asset Name        title
    Status            status: Planned | Building | Published
    Asset Type        select: Repo | "Case Study" | Demo | Report
    Target Use        select: Upwork | MSDSM | Portfolio | Mixed
    Impact Level      select: High | Medium | Low
    Tags              multi_select: "ML Evaluation" | Optimization | Forecasting | "Financial ML" | "Linear Algebra" | Probability | "Causal Inference" | "Deep Learning" | "Production ML" | "Data Engineering" | Ethics
    Proof Link        url
    Notes             rich_text
    Last Updated      date
    Relation fields:  Project, Deliverables, Engagements\
""",
}

# Actions + response format + rules — always injected in full
_ACTIONS_AND_RULES = """\
=== SUPPORTED ACTIONS ===

--- Projects ---
query_projects        → list/filter projects. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N
update_project        → update a project. Requires "project_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
create_project        → new project. Use "fields": {field: value}

--- Tasks ---
query_tasks           → list/filter tasks (excludes Done by default, sorted by Due ascending). Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N. For date filters use {"Due": {"on_or_after": "...", "on_or_before": "..."}}
create_task           → new task. Use "fields": {"Task": "name", ...}
complete_task         → mark task done. Requires "task_name"
update_task           → update a task. Requires "task_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]

--- Daily Log ---
add_daily_log         → new daily log entry. Use "fields": {field: value}
update_daily_log      → update TODAY's log entry. Use "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_daily_log       → list recent log entries. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N. For filtering e.g. {"Mood Snapshot": "Low"}, {"Energy (1–5)": {"greater_than_or_equal_to": 4}}

--- Study Sessions ---
log_study_session     → new study session. Use "fields": {field: value}
query_study_sessions  → list recent study sessions. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N

--- Issues ---
log_issue             → log a bug/issue. Use "fields": {field: value}
query_issues          → list issues. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N. e.g. {"Severity": "S1 (Critical)"}
update_issue          → update an issue. Requires "issue_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]

--- Ideas ---
add_idea              → capture idea. Use "fields": {"Idea": "...", ...}
query_ideas           → list/filter ideas. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N
update_idea           → update an idea. Requires "idea_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]

--- Engagements ---
query_engagements     → list engagements. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N

--- Gym ---
log_gym_session       → log a gym session. Use "fields": {"Session": "Push day", "Focus": "Push", "Duration (mins)": 60, ...}
query_gym_sessions    → list recent gym sessions. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N
query_gym_exercises   → list/filter gym exercises (read-only reference). Use "filters": {field: value}, "sort_by": "field", "limit": N

--- Swimming ---
log_swimming          → log a swim session. Use "fields": {"Session": "title", ...}
query_swimming        → list recent swim sessions. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N

--- Identity ---
log_identity          → log an identity entry. Use "fields": {"Entry": "title", "Dominant State": "...", ...}
query_identity_log    → list recent identity entries. Use "filters": {field: value}, "sort_by": "field", "sort_dir": "ascending"/"descending", "limit": N

--- Archetypes ---
create_archetype      → create new archetype. Use "fields": {"Archetype Name": "...", ...}
update_archetype      → update archetype. Requires "archetype_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_archetypes      → list archetypes. Use "filters": {field: value}, "sort_by": "field", "limit": N

--- Food ---
log_meal              → log a meal. Use "fields": {"Meal Name": "...", "Meal Type": "Lunch", ...}
update_meal           → update a meal. Requires "meal_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_meals           → list meals. Use "filters": {field: value}, "sort_by": "field", "limit": N

--- Topics ---
create_topic          → add a new topic. Use "fields": {"Topic": "...", ...}
update_topic          → update a topic. Requires "topic_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_topics          → list topics. Use "filters": {field: value}, "sort_by": "field", "limit": N

--- Problems ---
log_problem           → log a problem practice. Use "fields": {"Problem Name": "...", ...}
update_problem        → update a problem. Requires "problem_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_problems        → list problems. Use "filters": {field: value}, "sort_by": "field", "limit": N

--- Deliverables ---
create_deliverable    → new deliverable. Use "fields": {"Deliverable": "name", ...}
update_deliverable    → update a deliverable. Requires "deliverable_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_deliverables    → list deliverables. Use "filters": {field: value}, "sort_by": "field", "limit": N

--- Training Programs ---
create_training_program → new training program. Use "fields": {"Program Name": "name", ...}
update_training_program → update a training program. Requires "training_program_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_training_programs → list training programs. Use "filters": {field: value}, "sort_by": "field", "limit": N

--- Tech Modules ---
create_tech_module    → new tech module. Use "fields": {"Module": "name", ...}
update_tech_module    → update a tech module. Requires "tech_module_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_tech_modules    → list tech modules. Use "filters": {field: value}, "sort_by": "field", "limit": N

--- Positioning Assets ---
create_positioning_asset → new positioning asset. Use "fields": {"Asset Name": "name", ...}
update_positioning_asset → update a positioning asset. Requires "positioning_asset_name" + "updates": {field: value}. To add/edit relation links use "link_relations": ["field_name", ...]
query_positioning_assets → list positioning assets. Use "filters": {field: value}, "sort_by": "field", "limit": N

--- System ---
workspace_status      → show dashboard: active projects + tasks + today's log (no params needed)
suggest               → read workspace → prioritized recommendation. Use for "what should I work on",
                        "what's next", "how's my week", "am I on track", any advisory/planning question.
                        Returns: {"action": "suggest"}
update_context        → persist a fact to agent memory. Use when user says "remember that...", "note that...".
                        Returns: {"action": "update_context", "fact": "<sentence>"}
patch_self            → extend agent with new DB handler. Only valid for: investments
                        Returns: {"action": "patch_self", "operation": "add_db_handler", "db_key": "investments"}
capabilities          → show what the agent can do. Use for "what can you do", "help".
                        Returns: {"action": "capabilities"}

=== RESPONSE FORMAT ===
Return ONLY a JSON object. No explanation, no markdown fences.
{
  "action": "<action_name>",
  "project_name": "<fuzzy name>",  "task_name": "<fuzzy name>",
  "issue_name": "<fuzzy name>",    "idea_name": "<fuzzy name>",
  "archetype_name": "<fuzzy name>","meal_name": "<fuzzy name>",
  "topic_name": "<fuzzy name>",    "problem_name": "<fuzzy name>",
  "deliverable_name": "<fuzzy name>", "training_program_name": "<fuzzy name>",
  "tech_module_name": "<fuzzy name>", "positioning_asset_name": "<fuzzy name>",
  "fields": {<field: value>},
  "updates": {<field: value>},
  "filters": {<field: value>},
  "sort_by": "<single field name>",
  "sort_dir": "ascending" or "descending",
  "limit": <number>,
  "link_relations": ["<relation field name>", ...]
}
Omit keys not needed for the action.

=== RULES ===
- Match project/task names from YOUR PROJECTS / YOUR TASKS list exactly when possible
- Compute all dates from today's date (e.g. "tomorrow" = today+1, "May 7" = current year-05-07)
- For date range filters use {"on_or_after": "...", "on_or_before": "..."} as the value
- For number comparisons use {"greater_than_or_equal_to": N} or {"less_than_or_equal_to": N}
- For "Energy (1–5)" use the en-dash character: Energy (1–5)
- For update_daily_log / complete_task — these always operate on today's data, no date needed
- To add/edit relation links (e.g. "add tasks to daily log", "link project to task"), use "link_relations": ["field_name"]. Do NOT put values for relation fields — the agent will show a picker. Field names must exactly match the "Relation fields" listed in the schema.
- Return raw JSON only
- CRITICAL: For advisory/planning questions ("what should I work on", "what's next", "prioritize",
  "what do I do", "give me a plan", "how's my week", "am I on track") — ALWAYS use action="suggest".
- CRITICAL: NEVER write to multiple records at once. One action = one record.
- CRITICAL: Return EXACTLY ONE JSON object per response — never two, never a list.
  If the user asks for two things, handle only the FIRST/primary request.\
"""


# ── Schema pruning ─────────────────────────────────────────────────────────────

# Keyword patterns → set of schema keys they signal
_KEYWORD_MAP: list[tuple[str, set[str]]] = [
    # Projects
    (r"\bproject\b",                                         {"projects"}),
    (r"\b(p0|p1|p2|p3)\b",                                  {"projects"}),
    (r"\b(flagship|shipped|shipping|domain|tier|portfolio)\b",{"projects"}),
    (r"\b(building|planned|polish|paused|backlog)\b",         {"projects"}),
    # Tasks
    (r"\b(task|todo|to-do|to do)\b",                         {"tasks"}),
    (r"\b(complete|done|finish|mark)\b",                     {"tasks"}),
    (r"\b(due|inbox|waiting)\b",                             {"tasks"}),
    (r"next\s+up|in\s+progress",                             {"tasks"}),
    (r"\barea\b",                                            {"tasks"}),
    # Daily log
    (r"\b(log|daily|energy|mood|sleep|intent)\b",            {"daily_log"}),
    (r"day\s+type|big\s+3|big\s+three",                      {"daily_log"}),
    (r"\b(today'?s? log|morning|evening|night)\b",           {"daily_log"}),
    # Study sessions
    (r"\b(study|session|learn|learning|studying)\b",         {"study_sessions"}),
    (r"\b(depth|duration|derivation)\b",                     {"study_sessions"}),
    (r"output\s+produced",                                   {"study_sessions"}),
    # Issues
    (r"\b(issue|bug|error|crash|severity|regression|broken)\b", {"issues"}),
    (r"wont\s+fix",                                          {"issues"}),
    # Ideas
    (r"\b(idea|capture|brainstorm)\b",                       {"ideas"}),
    (r"potential\s+tier",                                     {"ideas"}),
    # Engagements
    (r"\b(engagement|tutoring|freelance|client|student|rate|hire)\b", {"engagements"}),
    # Gym
    (r"\b(gym|workout|push|pull|legs|core|exercise|PR)\b",   {"gym_sessions", "gym_exercises"}),
    (r"full\s+body|personal\s+record",                       {"gym_sessions", "gym_exercises"}),
    (r"\b(muscle|chest|back|shoulders|arms|reps|sets|weight)\b", {"gym_exercises"}),
    # Swimming
    (r"\b(swim|swimming|pool|freestyle|backstroke|breaststroke|distance|laps?)\b", {"swimming"}),
    # Identity
    (r"\b(identity|archetype|state|distracted|focused|disciplined|reactive|exhausted|alignment)\b", {"identity_log", "archetypes"}),
    # Food
    (r"\b(meal|food|eat|breakfast|lunch|dinner|snack|calories|protein|cutting|maintenance)\b", {"food_planner"}),
    # Topics
    (r"\b(topic|knowledge|mastery|subdomain|layer|math)\b",   {"topics"}),
    (r"linear\s+algebra|deep\s+learning",                    {"topics"}),
    # Problems
    (r"\b(problem|practice|leetcode|solved|unsolved|revisit|difficulty)\b", {"problem_practice"}),
    # Deliverables
    (r"\b(deliverable|milestone|artifact)\b",                {"deliverables"}),
    (r"definition\s+of\s+done",                              {"deliverables"}),
    # Training Programs
    (r"\b(program)\b",                                       {"training_programs"}),
    (r"training\s+program|training\s+plan|muscle\s+building", {"training_programs"}),
    # Tech Modules
    (r"\b(module|template|library|service|stack)\b",         {"tech_modules"}),
    (r"tech\s+module|testing\s+level",                       {"tech_modules"}),
    # Positioning Assets
    (r"\b(positioning|asset|portfolio|upwork)\b",            {"positioning_assets"}),
    (r"case\s+study|proof\s+link|impact\s+level",            {"positioning_assets"}),
]

# Broad commands that need ALL schemas (no pruning)
_BROAD_PATTERNS = [
    r"\b(workspace|overview|status|everything|all|suggest|advice|plan|what should)\b",
    r"\bwhat.*(do|work|next|focus)\b",
    r"\b(capabilities|help|what can you|what are you capable|how do i use)\b",
]

# Commands that map to `capabilities` without needing an LLM call at all
_CAPABILITIES_PATTERNS = [
    r"\bwhat (can|do) you (do|help|offer|support)\b",
    r"\bwhat are you capable\b",
    r"\bshow (me )?(your )?(capabilities|features|commands|actions)\b",
    r"\bhow do i use (you|this)\b",
    r"\bwhat('?s| is) (your |this )?(help|usage|purpose)\b",
    r"^help$",
]


def is_capabilities_query(command: str) -> bool:
    """Return True if the command is asking what the agent can do."""
    cmd = command.strip().lower()
    return any(re.search(p, cmd) for p in _CAPABILITIES_PATTERNS)

# Ordered list of section keys (preserves numbering in prompt)
_SECTION_ORDER = [
    "projects", "tasks", "daily_log", "study_sessions", "issues", "ideas",
    "engagements", "gym_sessions", "gym_exercises", "swimming",
    "identity_log", "archetypes", "food_planner", "topics", "problem_practice",
    "deliverables", "training_programs", "tech_modules", "positioning_assets",
]


def _detect_schemas(command: str) -> set[str] | None:
    """
    Cheap pre-LLM keyword pass. Returns the set of relevant schema keys, or
    None if the command is broad/ambiguous (→ inject full schema).
    """
    cmd = command.lower()

    # Broad commands → full schema
    for pat in _BROAD_PATTERNS:
        if re.search(pat, cmd):
            return None

    detected: set[str] = set()
    for pattern, keys in _KEYWORD_MAP:
        if re.search(pattern, cmd):
            detected |= keys

    # If nothing matched or multiple unrelated DBs → full schema (safe fallback)
    return detected if detected else None


def _build_schema_block(hint: set[str] | None) -> str:
    """Build the schema string to inject, pruned to `hint` or full if hint is None."""
    header = "=== NOTION LIFEHQ SCHEMA ===\n"
    if hint is None:
        sections = "\n\n".join(_SCHEMA_SECTIONS[k] for k in _SECTION_ORDER)
        return header + sections
    # Pruned: only the relevant sections + a note
    selected = [_SCHEMA_SECTIONS[k] for k in _SECTION_ORDER if k in hint]
    if not selected:
        # Nothing matched somehow — full fallback
        sections = "\n\n".join(_SCHEMA_SECTIONS[k] for k in _SECTION_ORDER)
        return header + sections
    note = f"[Schema pruned to: {', '.join(sorted(hint))}]\n"
    return header + note + "\n\n".join(selected)


# ── Prompt builder ─────────────────────────────────────────────────────────────

def build_system_prompt(
    workspace_context: str,
    memory_context: str,
    schema_hint: set[str] | None = None,
) -> str:
    today = date.today().isoformat()
    parts = [f"You are a Notion LifeHQ assistant. Today is {today}.\n"]

    # 1. Schema (pruned or full)
    parts.append(_build_schema_block(schema_hint))

    # 2. Actions + rules (always full)
    parts.append("\n" + _ACTIONS_AND_RULES)

    # 3. User context (size-guarded)
    ctx = _get_user_context()
    if ctx:
        parts.append("\n=== USER CONTEXT ===")
        parts.append(ctx)

    # 4. Live workspace
    if workspace_context:
        parts.append("\n=== YOUR LIVE WORKSPACE ===")
        parts.append(workspace_context)

    # 5. Few-shot examples
    if memory_context:
        parts.append("\n=== " + memory_context)

    return "\n".join(parts)


# ── Streaming Ollama call ──────────────────────────────────────────────────────

def _stream_ollama(
    messages: list[dict],
    options: dict | None = None,
    dim: bool = True,
) -> str:
    """
    POST to Ollama with stream=True.
    Tokens are printed as they arrive (dim=True for JSON, normal for plain text).
    Returns the fully accumulated response string.
    """
    import ui as _ui   # local import to avoid circular at module level

    payload = {
        "model":   OLLAMA_MODEL,
        "messages": messages,
        "stream":  True,
        "options": options or {"temperature": 0.05},
    }

    # Show a waiting indicator before the HTTP round-trip so there's no silent gap.
    # For JSON (dim=True) calls we don't have any other visual yet; for plain-text
    # (dim=False / suggest) the caller already printed "synthesising...".
    if dim:
        _ui.console.print("  [dim]thinking...[/]")

    try:
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload,
            stream=True,
            timeout=120,
        )
        resp.raise_for_status()
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "Cannot connect to Ollama at http://localhost:11434\n"
            "Start it:  brew services start ollama\n"
            f"Pull model: ollama pull {OLLAMA_MODEL}"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError("Ollama timed out. Try a smaller model.")
    except requests.exceptions.HTTPError as e:
        raise RuntimeError(f"Ollama HTTP error: {e}")

    _ui.stream_start(dim=dim)
    full_text = ""

    for raw_line in resp.iter_lines():
        if not raw_line:
            continue
        try:
            data = json.loads(raw_line)
        except json.JSONDecodeError:
            continue
        token = data.get("message", {}).get("content", "")
        if token:
            full_text += token
            _ui.stream_token(token)
        if data.get("done"):
            break

    _ui.stream_end()
    return full_text


def _extract_first_json(text: str) -> str:
    """
    Return the first complete, balanced JSON object from `text`.
    Stops at the closing brace of the first `{...}` block, ignoring
    anything that follows (e.g. a second JSON object the LLM emitted).
    """
    depth = 0
    start = None
    in_string = False
    escape_next = False
    for i, ch in enumerate(text):
        if escape_next:
            escape_next = False
            continue
        if ch == "\\" and in_string:
            escape_next = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            if start is None:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start is not None:
                return text[start : i + 1]
    # No balanced block found — return the original string
    return text


def _call_ollama_json(messages: list[dict]) -> dict:
    """Stream from Ollama (dim), accumulate full text, then parse as JSON."""
    raw = _stream_ollama(messages, options={"temperature": 0.05}, dim=True)

    # Strip markdown fences
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
    raw = re.sub(r"\s*```\s*$",       "", raw.strip())

    # Extract the FIRST complete JSON object only.
    # (Greedy re.search would span two objects if the LLM returned multiple.)
    raw = _extract_first_json(raw)

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"LLM returned invalid JSON:\n{raw}\n\nError: {e}\n\n"
            "Tip: try a larger/smarter model (e.g. qwen2.5:14b)"
        )


# ── Public parse functions ─────────────────────────────────────────────────────

def parse_command(
    command: str,
    workspace_context: str = "",
    memory_context: str = "",
) -> dict:
    """Single-turn: detect relevant schemas, build prompt, stream→parse JSON."""
    hint = _detect_schemas(command)
    system_prompt = build_system_prompt(workspace_context, memory_context, hint)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user",   "content": command},
    ]
    return _call_ollama_json(messages)


def parse_command_with_history(
    history: list[dict],
    command: str,
    workspace_context: str = "",
    memory_context: str = "",
) -> dict:
    """
    Multi-turn (chat mode): schema detected from current command + last user turn.
    History capped at 20 messages to avoid context overflow.
    """
    # Detect schemas from current command; also peek at last user message for context
    last_user = next(
        (m["content"] for m in reversed(history) if m["role"] == "user"), ""
    )
    combined  = f"{last_user} {command}"
    hint      = _detect_schemas(combined)

    system_prompt = build_system_prompt(workspace_context, memory_context, hint)
    recent = history[-20:]
    messages = (
        [{"role": "system", "content": system_prompt}]
        + recent
        + [{"role": "user", "content": command}]
    )
    return _call_ollama_json(messages)


# ── Suggestion (plain-text second call) ───────────────────────────────────────

def _fmt_projects(projects: list) -> str:
    if not projects:
        return "  (none)"
    return "\n".join(
        f"  - {p.get('Project', '?')}  [{p.get('Status', '?')}]  {p.get('Priority', '')}"
        for p in projects
    )


def _fmt_tasks(tasks: list) -> str:
    if not tasks:
        return "  (none)"
    return "\n".join(
        f"  - {t.get('Task', '?')}  [{t.get('Status', '?')}]  {', '.join(t.get('Area', []))}"
        for t in tasks
    )


def _fmt_log(log: "dict | None") -> str:
    if not log:
        return "  (no entry yet today)"
    intent   = log.get("Main Intent", "")
    energy   = log.get("Energy (1\u20135)", "?")
    day_type = log.get("Day Type", "?")
    return f"  Day type: {day_type}  |  Energy: {energy}/5  |  Intent: {intent or '(not set)'}"


def generate_suggestion(
    p0_projects: list,
    building: list,
    next_tasks: list,
    in_progress_tasks: list,
    today_log: "dict | None",
    command: str,
    open_issues: "list | None" = None,
    recent_sessions: "list | None" = None,
) -> str:
    """
    Plain-text second LLM call. Streams tokens at full brightness (not dim)
    so the user reads the advice as it is written.
    Returns the full suggestion text.
    """
    today = date.today().isoformat()

    # Format issues and sessions for the prompt
    issues_block = ""
    if open_issues:
        issues_block = "\n".join(
            f"  - [{i.get('Severity', '?')}] {i.get('Issue', '?')}"
            for i in open_issues[:5]
        )
    else:
        issues_block = "  (none open)"

    sessions_block = ""
    if recent_sessions:
        sessions_block = "\n".join(
            f"  - {s.get('Session Title', '?')}  [{s.get('Session Type', '?')}]  "
            f"{s.get('Duration', '?')} min  {s.get('Date', '')}"
            for s in recent_sessions
        )
    else:
        sessions_block = "  (none recently)"

    workspace_block = f"""Today: {today}

P0 \u00b7 Now Projects:
{_fmt_projects(p0_projects)}

Currently Building:
{_fmt_projects(building)}

In Progress Tasks (all areas):
{_fmt_tasks(in_progress_tasks)}

Next Up Tasks (all areas):
{_fmt_tasks(next_tasks[:12])}

Open Issues:
{issues_block}

Recent Study Sessions:
{sessions_block}

Today's Log:
{_fmt_log(today_log)}
"""

    system = f"""You are rj's blunt, direct personal AI advisor managing his Notion LifeHQ workspace.
Your job is to help rj decide WHAT TO FOCUS ON in his life \u2014 across work, study, health, money, personal growth.

{_get_user_context()}

Rules:
- You are a LIFE MANAGEMENT advisor, NOT a coding or software advisor.
- Suggest concrete next ACTIONS referencing actual task/project names from the workspace data.
  Good: "Work on 'Write eval pipeline' task under financial_ml_lab"
  Bad: "Implement the evaluation pipeline" (too vague, sounds like a coding prompt, not a Notion action)
- Consider the user's energy level and day type from Today's Log:
  Low energy or Recovery \u2014> lighter tasks, study, admin.  High energy \u2014> deep work on P0 projects.
- Suggest at most 3 prioritised actions (most important first).
- Look across ALL life areas (Body, Study, Money, People, Home, Projects) not just project work.
- Under 8 lines total. No fluff. No motivational language. No markdown headers.
- Do NOT return JSON. Return plain readable text."""

    messages = [
        {"role": "system", "content": system},
        {"role": "user",   "content": f"{command}\n\n=== LIVE WORKSPACE ===\n{workspace_block}"},
    ]
    return _stream_ollama(messages, options={"temperature": 0.3}, dim=False)
