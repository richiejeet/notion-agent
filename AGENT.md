# notion-agent — Complete Reference

> Local AI agent that manages the Notion LifeHQ workspace from terminal using natural language.
> No cloud LLM — everything runs on your machine via Ollama.

---

## What is this?

Instead of opening Notion to log something, update a project, or check what to work on, you type
a plain English sentence in your terminal and the agent handles it. It understands your workspace,
asks for confirmation before changing anything, and gets smarter the more you use it.

```bash
python agent.py "update financial_ml_lab status to Polish"
python agent.py --chat      # persistent conversation loop
```

---

## Folder structure

```
notion-agent/
│
├── agent.py          ← Entry point. CLI flags, dispatch loop, chat mode.
├── llm.py            ← Ollama integration. Builds prompts, parses JSON actions.
├── notion_ops.py     ← All Notion REST API read/write calls (raw requests, no SDK).
├── workspace.py      ← Caches live project + task names. Auto-refreshes hourly.
├── memory.py         ← Saves every successful command; injects as few-shot examples.
├── self_patch.py     ← Self-extension engine. Generates code to add new DB handlers.
├── ui.py             ← All terminal output (Rich tables, spinners, diffs, panels).
├── config.py         ← Loads database IDs from databases.json (gitignored), Ollama + cache settings.
├── context.md        ← Who you are, goals, deadlines, preferences. Loaded every call. Gitignored — copy context.example.md.
├── notion_client.py  ← Stub. Shadows the notion-client SDK package (which conflicts).
│                        Actual API calls use raw requests in notion_ops.py.
├── .env              ← NOTION_TOKEN (gitignored, never committed).
├── requirements.txt  ← Python dependencies.
│
└── .cache/           ← Auto-created at runtime (gitignored)
    ├── workspace.json   live project/task snapshot, refreshes hourly
    └── memory.jsonl     log of every successful command
```

---

## How the pipeline works

Every natural language command goes through this exact sequence:

```
you type a command
       │
       ▼
1. workspace.py   — load .cache/workspace.json (auto-refresh if >1hr old)
                    gives the LLM your real project names + open tasks
       │
       ▼
2. memory.py      — load last 10 successful commands from .cache/memory.jsonl
                    gives the LLM examples of your personal shorthand
       │
       ▼
2.5 memory.py     — replay cache check: is this command identical (or near-identical)
   (agent.py)       to a recent successful one? If yes, offer to reuse the cached action
                    — skips the LLM call entirely if accepted
       │
       ▼
3. llm.py         — schema pruning: detect which DBs the command touches (regex pass)
                    build system prompt with only relevant DB schemas + context.md
                    + workspace + examples; stream tokens to terminal as they arrive
                    Ollama returns a JSON action object
       │
       ▼
4. agent.py       — parse the JSON action
   (confirmation) — CREATE actions: interactive field-filling walkthrough (all fields + relations)
                  — UPDATE actions with link_relations: y/n for scalars + interactive relation picker
                  — other WRITE actions: show preview → ask y/n → abort if n
       │
       ▼
5. notion_ops.py  — execute against the Notion REST API
   (or suggest)     (for suggest: second LLM call with live data → plain-text stream)
   (or self_patch)  (for patch_self: generate + diff + confirm + apply code changes)
       │
       ▼
6. memory.py      — save command + action to .cache/memory.jsonl
   workspace.py   — mark cache stale if something was written
       │
       ▼
7. ui.py          — print result + timing footer
```

---

## The system prompt

Every Ollama call receives a layered system prompt built from four sources:

| Layer | Source | Purpose |
|---|---|---|
| 1. Schema | `llm.py` (hardcoded) | DB schemas pruned to only what the command needs; full schema as fallback |
| 2. User context | `context.md` | Who rj is, goals, deadlines, preferences — reloaded fresh every call |
| 3. Live workspace | `workspace.py` | Exact project names + open task names from Notion right now |
| 4. Few-shot examples | `memory.py` | Last 10 successful commands showing rj's personal shorthand |

The LLM always knows your exact project names (no guessing), your priorities
(financial_ml_lab first), and your patterns ("the lab" → `financial_ml_lab` after a few uses).

Schema pruning typically cuts prompt size by 60–70% for single-DB commands. Broad queries
("workspace status", "what should I work on") always receive the full schema.

---

## Self-improvement mechanism

**Pattern learning (automatic):** Every successful command is appended to `.cache/memory.jsonl`.
On the next call, the 10 most recent are injected as few-shot examples. After ~20 uses the agent
knows your shorthand. After ~50 it mirrors your exact phrasing.

**Context updates (manual):** Teach the agent new facts about you:
```bash
python agent.py "remember that I finished the eval pipeline today"
python agent.py "note that financial_ml_lab deadline moved to May 14"
```
This appends a timestamped bullet to the `## Memory Log` section of `context.md`.
After saving, the last 5 memory log entries are printed so you can see what the agent
has accumulated over time. All future calls will see the new fact immediately.

**Self-patching (code-writing):** Only needed for `investments` (the one remaining unstubbed database):
```bash
python agent.py "add investments support"
```
See the [Self-patching](#self-patching) section below.

---

## context.md — persistent user identity

Reloaded from disk on every LLM call. Tells Ollama who rj is so it can reason about
priorities, not just execute commands blindly. Because it reloads fresh each call, any
`update_context` write during a session is immediately visible to the next command —
no restart needed.

Key rules baked in:
- When asked "what should I work on" → always prioritise `financial_ml_lab`
- Never suggest large plans — suggest the next single action
- `financial_ml_lab` deadline: May 7 2026 (hard)
- MSDSM portfolio deadline: June 30 2026

**Size guard:** If `context.md` grows beyond ~1 500 tokens (≈ 6 000 characters), the oldest
entries are silently truncated from the top so only the most recent context is sent. A one-time
warning is printed via the terminal UI. To permanently fix it, prune old entries from the file.

---

## All flags and modes

```bash
# Single command, then exit
python agent.py "<natural language command>"

# Interactive multi-turn session (keeps conversation history)
python agent.py --chat

# Utility flags (no LLM call)
python agent.py --status     # workspace dashboard: active projects + tasks + today's log
python agent.py --refresh    # force-rebuild workspace cache from Notion, then exit
python agent.py --history    # show last 20 commands and their success/fail status
```

### Inside `--chat` mode

```
/status    show workspace overview
/refresh   force-reload workspace from Notion
/history   show last 20 commands
/exit      quit (also: Ctrl+C)
```

---

## Example commands

```bash
# Advisory — reads only, no confirmation needed
python agent.py "what should i work on next"
python agent.py "workspace status"
python agent.py "what can you do"

# Projects
python agent.py "show all P0 projects"
python agent.py "show building projects"
python agent.py "update financial_ml_lab status to Polish"
python agent.py "create project: quant-backtest, status Planned, domain AI / Quant"

# Tasks
python agent.py "show open tasks"
python agent.py "add task: write README, area Projects, due 2026-04-01"
python agent.py "complete task: fix regression bug"
python agent.py "update task: write README, priority P1 Critical"

# Daily Log
python agent.py "add daily log for today: deep work, energy 4, intent built eval pipeline"
python agent.py "update today's log energy to 5"
python agent.py "show recent logs"

# Study Sessions
python agent.py "log study session: ML, deep, 90 minutes, output Code"
python agent.py "show recent study sessions"

# Issues
python agent.py "log issue: data.py crashes on missing column, severity S2 High, type Bug"
python agent.py "update issue: data.py crash, status Resolved"
python agent.py "show open issues"

# Ideas
python agent.py "add idea: build a CLI dashboard for LifeHQ, area Projects"
python agent.py "update idea: CLI dashboard, status In Progress"
python agent.py "show ideas"

# Engagements
python agent.py "show active engagements"

# Gym
python agent.py "log gym session: Push day, 60 min"
python agent.py "show gym sessions"
python agent.py "show gym exercises for chest"

# Swimming
python agent.py "log swimming: freestyle, 30 laps, 45 min"
python agent.py "show swimming sessions"

# Identity & Archetypes
python agent.py "log identity: Focused Builder, active"
python agent.py "show identity log"
python agent.py "create archetype: The Scholar"
python agent.py "show archetypes"

# Food Planner
python agent.py "log meal: chicken rice, lunch, 600 cal"
python agent.py "show meals"

# Topics
python agent.py "create topic: Graph Theory, mastery Beginner"
python agent.py "show topics"

# Problem Practice
python agent.py "log problem: Two Sum, Easy, leetcode, solved"
python agent.py "show problems"

# Context memory
python agent.py "remember that I finished the eval pipeline today"
python agent.py "note that financial_ml_lab deadline moved to May 14"
```

---

## Supported actions

### Core databases (7 — original)

| Action | Type | What it does |
|---|---|---|
| `query_projects` | read | List/filter projects |
| `update_project` | **write** | Update fields on one project |
| `create_project` | **write** | Create a new project page |
| `query_tasks` | read | List/filter tasks |
| `create_task` | **write** | Create a new task |
| `complete_task` | **write** | Mark a task done |
| `update_task` | **write** | Update fields on one task |
| `add_daily_log` | **write** | Create today's log entry |
| `update_daily_log` | **write** | Update today's existing log entry |
| `query_daily_log` | read | Show recent log entries (supports date filters) |
| `log_study_session` | **write** | Log a study session |
| `query_study_sessions` | read | Show recent study sessions (supports filters) |
| `log_issue` | **write** | Log a bug/issue |
| `update_issue` | **write** | Update fields on an issue |
| `query_issues` | read | Show open issues (supports filters) |
| `add_idea` | **write** | Capture an idea |
| `update_idea` | **write** | Update fields on an idea |
| `query_ideas` | read | List ideas |
| `query_engagements` | read | Show active engagements (supports filters) |

### Extended databases (12 — newly wired)

| Action | Type | What it does |
|---|---|---|
| `log_gym_session` | **write** | Log a gym workout |
| `query_gym_sessions` | read | Show recent gym sessions |
| `query_gym_exercises` | read | Browse exercise library (muscle, equipment, etc.) |
| `log_swimming` | **write** | Log a swim session |
| `query_swimming` | read | Show recent swimming sessions |
| `log_identity` | **write** | Log identity state entry |
| `query_identity_log` | read | Show identity log entries |
| `create_archetype` | **write** | Create archetype entry |
| `update_archetype` | **write** | Update archetype fields |
| `query_archetypes` | read | Show archetypes |
| `log_meal` | **write** | Log a meal |
| `update_meal` | **write** | Update meal fields |
| `query_meals` | read | Show recent meals |
| `create_topic` | **write** | Create knowledge topic |
| `update_topic` | **write** | Update topic fields |
| `query_topics` | read | Show topics |
| `log_problem` | **write** | Log problem practice |
| `update_problem` | **write** | Update problem fields |
| `query_problems` | read | Show problem practice entries |
| `create_deliverable` | **write** | Create a deliverable/milestone |
| `update_deliverable` | **write** | Update deliverable fields |
| `query_deliverables` | read | Show deliverables |
| `create_training_program` | **write** | Create a training program |
| `update_training_program` | **write** | Update training program fields |
| `query_training_programs` | read | Show training programs |
| `create_tech_module` | **write** | Create a tech module |
| `update_tech_module` | **write** | Update tech module fields |
| `query_tech_modules` | read | Show tech modules |
| `create_positioning_asset` | **write** | Create a positioning asset |
| `update_positioning_asset` | **write** | Update positioning asset fields |
| `query_positioning_assets` | read | Show positioning assets |

### System actions

| Action | Type | What it does |
|---|---|---|
| `workspace_status` | read | Workspace overview dashboard |
| `capabilities` | read | Show everything the agent can do |
| `suggest` | read | Read workspace → second LLM call → plain-text recommendation |
| `update_context` | **write** | Append a new fact to `context.md` |
| `patch_self` | **code** | Generate + apply code to extend the agent |

All **write** actions require confirmation before executing. Create/log actions use interactive field-filling; update actions use y/n for scalar fields + interactive relation picker when `link_relations` is present.

---

## Databases connected (20)

| Key | Database | Handler status |
|---|---|---|
| `projects` | Projects (Master) | Full CRUD |
| `daily_log` | Daily Log | Full CRUD |
| `tasks` | Tasks | Full CRUD |
| `study_sessions` | Study Sessions | Create + list |
| `issues` | Issues | Full CRUD |
| `ideas` | Ideas Inbox | Full CRUD |
| `engagements` | Engagements | Read (list + filter) |
| `gym_sessions` | Gym Sessions | Create + list |
| `gym_exercises` | Gym Exercises | Read only (exercise library) |
| `swimming` | Swimming Sessions | Create + list |
| `identity_log` | Identity Log | Create + list |
| `archetypes` | Archetype Tracker | Full CRUD |
| `food_planner` | Food Planner | Full CRUD |
| `topics` | Topics | Full CRUD |
| `problem_practice` | Problem Practice | Full CRUD |
| `deliverables` | Deliverables / Milestones | Full CRUD |
| `training_programs` | Training Programs | Full CRUD |
| `tech_modules` | Tech Modules | Full CRUD |
| `positioning_assets` | Positioning Assets | Full CRUD |
| `investments` | Monthly Investments | Config only — use `patch_self` to add |

---

## Shared helpers in notion_ops.py

To avoid duplicating filter/CRUD logic across 20 databases, `notion_ops.py` uses shared generic helpers:

| Helper | Purpose |
|---|---|
| `_build_filter(schema, filters, base_conditions)` | Build Notion filter payload from a dict of field→value pairs. Handles select, status, multi_select, text, number (with operators like `{"greater_than_or_equal_to": 4}`), date (with operators like `{"on_or_after": "..."}`) and checkbox |
| `_generic_list(db_key, schema, filters, sort_prop, sort_dir, limit, base_conditions)` | Query + flatten results from any database with optional filters |
| `_generic_update(schema, page_id, updates, relations)` | Update any writable fields on a page (optionally with relation links) |
| `_generic_create(db_key, schema, fields, title_field, auto_date, relations)` | Create a page in any database (optionally with relation links) |
| `_generic_find(db_key, schema, name, title_field)` | Find a page by title (fuzzy match via contains filter) |

The original 7 database handlers remain as-is for backward compatibility. The 12 new database handlers use these generics.

---

## Interactive field-filling

All **create/log actions** (17 total) go through an interactive walkthrough instead of a simple y/n confirmation. This is implemented in `ui.interactive_fill()` and routed from `agent.py` via the `CREATE_ACTIONS` set (derived from `ACTION_REGISTRY`).

### How it works

```
User says "log gym session: push day, 60 min"
    → LLM extracts: {"action": "log_gym_session", "fields": {"Session": "Push day", "Duration": 60}}
    → agent.py sees act in CREATE_ACTIONS
    → Looks up ACTION_REGISTRY["log_gym_session"] → (db_key, schema, title_field, auto_date)
    → Calls ui.interactive_fill() with:
        - schema (all scalar fields for this DB)
        - prefilled fields from LLM
        - SELECT_OPTIONS for numbered option lists
        - RELATION_FIELDS for this DB (if any)
    → User walks through each field, adjusting or skipping
    → User fills relation fields with autocomplete from live Notion data
    → Returns (fields_dict, relations_dict)
    → agent.py passes both to the dispatch handler
    → Handler calls notion_ops create function with relations= param
```

### Metadata dicts in notion_ops.py

| Dict | Purpose |
|---|---|
| `SELECT_OPTIONS` | `(db_key, field_name) → [option_strings]` for every select/status/multi_select field (~95 entries) |
| `RELATION_FIELDS` | `db_key → {field_name: target_db_key}` for all relation fields across all databases (two-way) |
| `ACTION_REGISTRY` | `action_name → (db_key, schema_dict, title_field, auto_date_bool)` for all 17 create/log actions |
| `UPDATE_REGISTRY` | `update_action_name → db_key` for all 13 update actions — used to look up available relation fields |
| `RELATION_QUERY_DEFAULTS` | `db_key → {filter, sorts}` — smart defaults for relation option fetching (e.g. exclude Done tasks, sort by deadline) |

### Relation fields supported

All relation fields that point to databases in `config.py` are surfaced during interactive fill. Two-way relations (e.g. Tasks↔Projects) can be linked from either side.

| Database | Relation Field | Links to |
|---|---|---|
| Projects | Engagements | Engagements |
| Projects | Topics | Topics |
| Projects | Tasks | Tasks |
| Projects | Milestones | Deliverables |
| Projects | Tech Module | Tech Modules |
| Projects | Positioning Assets | Positioning Assets |
| Tasks | Project | Projects |
| Tasks | Engagements | Engagements |
| Tasks | Day | Daily Log |
| Tasks | Study Sessions | Study Sessions |
| Tasks | Deliverables | Deliverables |
| Daily Log | Tasks | Tasks |
| Daily Log | Study Sessions | Study Sessions |
| Daily Log | Gym Sessions | Gym Sessions |
| Daily Log | Swimming Sessions | Swimming |
| Daily Log | Identity Log | Identity Log |
| Daily Log | Food | Food Planner |
| Study Sessions | Topics Covered | Topics |
| Study Sessions | Linked Tasks | Tasks |
| Study Sessions | Problem Practice | Problem Practice |
| Study Sessions | Daily Log | Daily Log |
| Issues | Project | Projects |
| Issues | Tasks | Tasks |
| Issues | Deliverable | Deliverables |
| Gym Sessions | Gym Exercises | Gym Exercises |
| Gym Sessions | Daily Log | Daily Log |
| Gym Sessions | Training Programs | Training Programs |
| Swimming | Daily Log | Daily Log |
| Swimming | Training Programs | Training Programs |
| Identity Log | Archetype | Archetypes |
| Identity Log | Daily Log | Daily Log |
| Archetypes | Identity Log | Identity Log |
| Food Planner | Daily Log | Daily Log |
| Topics | Study Sessions | Study Sessions |
| Topics | Problem Practice | Problem Practice |
| Topics | Projects (Master) | Projects |
| Problem Practice | Topic | Topics |
| Problem Practice | Linked Project | Projects |
| Problem Practice | Study Sessions | Study Sessions |
| Deliverables | Project | Projects |
| Deliverables | Tasks | Tasks |
| Deliverables | Dependencies | Deliverables |
| Deliverables | Positioning Assets | Positioning Assets |
| Training Programs | Gym Sessions | Gym Sessions |
| Training Programs | Swimming Sessions | Swimming |
| Tech Modules | Projects | Projects |
| Tech Modules | Dependencies | Tech Modules |
| Positioning Assets | Project | Projects |
| Positioning Assets | Deliverables | Deliverables |
| Positioning Assets | Engagements | Engagements |

**Note:** Ideas Inbox has no relation fields (its "Linked Project" is a text field, not a relation).

During interactive fill, each relation field shows a numbered list of entries from the target database (fetched via `fetch_relation_options()`). Users pick by number, search by name, or skip.

### Relation editing on update actions

Update actions also support editing relation fields via the `link_relations` mechanism:

```
User says "add tasks to today's daily log"
    → LLM returns: {"action": "update_daily_log", ..., "link_relations": ["Tasks"]}
    → agent.py sees link_relations on a WRITE_ACTION
    → Looks up UPDATE_REGISTRY["update_daily_log"] → "daily_log"
    → Gets available relations from RELATION_FIELDS["daily_log"]
    → Filters to only requested fields (["Tasks"])
    → Calls ui.interactive_relation_pick() with the filtered relation fields
    → User picks entries from numbered list or searches by name
    → Returns {field_name: [page_ids]}
    → agent.py passes as relations= to the update dispatch handler
```

The LLM is instructed to emit `"link_relations": ["field_name", ...]` when the user wants to add/edit relation links. It does NOT put values for relation fields — the agent shows a picker instead.

### Key helpers

| Helper | Purpose |
|---|---|
| `fetch_relation_options(db_key, limit=30)` | Queries the target DB with smart defaults from `RELATION_QUERY_DEFAULTS` and returns `[{"_id": "page-id", "name": "title"}, ...]` |
| `search_relation_options(db_key, query, limit=10)` | Live Notion API title-contains search combined with smart defaults — used for autocomplete when the user types a name instead of picking a number |

---

## Self-patching

The agent can write Python code to extend itself. This is handled by `self_patch.py`.
Currently only `investments` remains unstubbed — all other databases have full handlers.

### How it works

```
python agent.py "add investments support"
       │
       ▼
Ollama parses → {"action": "patch_self", "operation": "add_db_handler", "db_key": "investments"}
       │
       ▼
self_patch.py:
  1. Fetches live Notion schema for investments (real field names + types from API)
  2. Generates code using deterministic templates (no LLM — no hallucination risk)
  3. Shows colour-coded diffs for all 3 files
  4. Asks: "Apply all 3 patches? (y/n)"
  5. If git repo exists: commits current state as safety checkpoint
  6. Applies each patch + validates Python syntax → auto-reverts on failure
```

---

## Performance optimisations

### 1. Schema pruning (60–70% smaller prompts)

`llm.py` runs a regex pass on the command before building the prompt. It detects which
databases the command mentions and injects only those schema blocks. Broad keywords
(`workspace`, `status`, `suggest`, `overview`) always get the full 15-section schema.

### 2. Ollama token streaming

All Ollama calls use `stream=True`. Tokens print as they arrive. A `thinking...` line
appears before the HTTP connection for JSON calls.

### 3. Replay cache (skip LLM for repeated commands)

Before calling the LLM, `memory.find_replay()` checks whether the command matches a
recent successful one (exact, normalised, or SequenceMatcher ≥ 0.92). Read actions replay
silently; write actions ask first.

### 4. context.md size guard + fresh reload

`context.md` is re-read from disk on every call. If it exceeds ~1500 tokens, oldest entries
are truncated. A warning is printed once per session.

### 5. Full spinner coverage

Every user-visible wait has either a spinner or streaming tokens on screen — no silent gaps.

---

## Chat mode vs single-shot mode

| | Single-shot | Chat (`--chat`) |
|---|---|---|
| Command style | One command, then exits | Stay in a loop |
| Conversation history | None — each call is fresh | Full history sent to Ollama each turn |
| Follow-ups ("actually change that") | Won't work | Works |
| Workspace load | Every call | Once at session start (faster) |
| Timing shown | workspace + llm + notion + total | llm + notion only |
| Best for | Quick one-off updates | Planning sessions, chained updates |

History is capped at 20 messages in chat mode.

---

## Configuration via environment variables

| Variable | Default | What it controls |
|---|---|---|
| `NOTION_TOKEN` | (required) | Notion integration token |
| `OLLAMA_MODEL` | `qwen2.5:14b` | Which Ollama model to use (or any Ollama-compatible model) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server address |
| `CACHE_TTL` | `3600` | Workspace cache lifetime in seconds |
| `MEMORY_MAX` | `40` | Max commands to keep in memory file |
| `PROMPT_EXAMPLES` | `10` | How many past commands to inject per call |

---

## Known issues and quirks

- **`notion_client.py` stub**: Must exist but stay nearly empty. If the `notion-client`
  PyPI package is installed, Python shadows it with this local file.

- **Tasks use `status` type, not `select`**: Payload is `{"status": {"name": "..."}}`.
  Already handled correctly in `notion_ops.py`.

- **Deadline is a rollup (read-only)**: The "Deadline" field in Projects is computed from
  linked Milestones and cannot be set directly.

- **Duplicate `financial_ml_lab` pages**: Two pages with the same name exist in Notion.
  The agent matches the first one returned.

- **Investments schema unknown**: The `investments` database has no handler yet because
  the field schema hasn't been mapped. Use `patch_self` to add it.
