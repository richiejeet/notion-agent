# notion-agent — User Manual

> Talk to your Notion workspace from the terminal. No browser, no clicking, no friction.

---

## Table of Contents

1. [Quick Start](#1-quick-start)
2. [How It Works](#2-how-it-works)
3. [Running Commands](#3-running-commands)
4. [Chat Mode](#4-chat-mode)
5. [Database Guide](#5-database-guide)
   - [Projects](#projects)
   - [Tasks](#tasks)
   - [Daily Log](#daily-log)
   - [Study Sessions](#study-sessions)
   - [Issues](#issues)
   - [Ideas](#ideas)
   - [Engagements](#engagements)
   - [Gym Sessions](#gym-sessions)
   - [Gym Exercises](#gym-exercises)
   - [Swimming](#swimming)
   - [Identity Log](#identity-log)
   - [Archetypes](#archetypes)
   - [Food Planner](#food-planner)
   - [Topics](#topics)
   - [Problem Practice](#problem-practice)
   - [Deliverables](#deliverables)
   - [Training Programs](#training-programs)
   - [Tech Modules](#tech-modules)
   - [Positioning Assets](#positioning-assets)
6. [Advisory Commands](#6-advisory-commands)
7. [Teaching the Agent](#7-teaching-the-agent)
8. [Utility Commands](#8-utility-commands)
9. [Write Confirmation](#9-write-confirmation)
10. [Tips & Tricks](#10-tips--tricks)
11. [Setup](#11-setup)
12. [Configuration](#12-configuration)
13. [Troubleshooting](#13-troubleshooting)

---

## 1. Quick Start

```bash
# See what's going on
python agent.py --status

# Ask a question
python agent.py "what should i work on next"

# Update something
python agent.py "update financial_ml_lab status to Polish"

# Start a conversation
python agent.py --chat
```

That's it. Type what you want in plain English. The agent figures out which database to hit, what fields to set, and executes it — after asking for confirmation on anything that writes data.

---

## 2. How It Works

```
You type a sentence
    → Agent loads your workspace context (cached project/task names)
    → Agent loads your command history (learns your shorthand)
    → Ollama (local LLM) interprets your intent → returns a structured action
    → You see a preview of what will happen
    → For creates/logs: interactive field-filling walkthrough (see §9)
    → For other writes: you confirm with y/n
    → Agent executes against Notion API
    → Result displayed with timing
```

**Everything runs locally.** Your commands go to Ollama on `localhost:11434`, not to any cloud service. The only external calls are to Notion's API to read/write your data.

**The agent learns from you.** Every successful command is saved. After ~20 uses it knows your shorthand ("the lab" → `financial_ml_lab`, "fml" → `financial_ml_lab`). After ~50 it mirrors your phrasing exactly.

---

## 3. Running Commands

### Single command (run and exit)

```bash
python agent.py "your command here"
```

### What you'll see

```
  ⚡ action: query_projects  filters: {"Priority": "P0 · Now"}

  Project              Status     Priority    Domain
  financial_ml_lab     Building   P0 · Now    AI / ML
  ...

  ⏱  workspace 0.3s  ·  llm 4.1s  ·  notion 0.5s  ·  total 4.9s
```

The timing footer shows where time was spent. The LLM call (3–6s) is usually the bottleneck.

---

## 4. Chat Mode

```bash
python agent.py --chat
```

Opens an interactive session. Your conversation history is preserved, so follow-ups work:

```
you → show P0 projects
agent → [shows projects]

you → update the first one to Polish status
agent → [knows "the first one" = financial_ml_lab from context]
```

### Slash commands inside chat

| Command | What it does |
|---------|-------------|
| `/status` | Show workspace dashboard |
| `/refresh` | Force-reload workspace data from Notion |
| `/history` | Show last 20 commands |
| `/exit` | Quit (also Ctrl+C) |

---

## 5. Database Guide

The agent is connected to **20 databases** in your LifeHQ workspace. Here's every command you can run, organized by database.

---

### Projects

Your master project tracker. Every project has a status, priority, and domain.

**Read:**
```bash
python agent.py "show all projects"
python agent.py "show P0 projects"
python agent.py "show building projects"
python agent.py "show projects in AI/ML domain"
```

**Write:**
```bash
python agent.py "update financial_ml_lab status to Polish"
python agent.py "update financial_ml_lab priority to P1 Next"
python agent.py "create project: quant-backtest, status Planned, domain AI / Quant, priority P1 Next"
```

**Key fields:** Project (name), Status (select), Priority (select), Domain (select), Tier (select), Description (text)

---

### Tasks

Individual tasks linked to projects or areas.

**Read:**
```bash
python agent.py "show open tasks"
python agent.py "show in-progress tasks"
python agent.py "show tasks due this week"
python agent.py "show tasks in Projects area"
```

**Write:**
```bash
python agent.py "add task: write README, area Projects, due 2026-04-01"
python agent.py "add task: fix regression bug, priority P1 Critical"
python agent.py "complete task: fix regression bug"
python agent.py "update task: write README, priority P1 Critical"
```

**Key fields:** Task (name), Status (status), Priority (select), Area (select), Due (date)

---

### Daily Log

One entry per day tracking how your day went.

**Read:**
```bash
python agent.py "show recent logs"
python agent.py "show today's log"
python agent.py "show logs from last week"
```

**Write:**
```bash
python agent.py "add daily log for today: deep work, energy 4, sleep 7.5"
python agent.py "add daily log: intent was build eval pipeline, output Code"
python agent.py "update today's log energy to 5"
python agent.py "update today's log: day type Deep Work, focus 4"
```

**Key fields:** Date (date), Day Type (select), Energy (number 1–5), Focus (number 1–5), Sleep (number), Intent (text), Logged-in Time (date), Logged-out Time (date)

---

### Study Sessions

Track focused study/learning time.

**Read:**
```bash
python agent.py "show recent study sessions"
python agent.py "show study sessions this week"
python agent.py "show deep study sessions"
```

**Write:**
```bash
python agent.py "log study session: ML, deep, 90 minutes, output Code"
python agent.py "log study session: System Design, shallow, 45 min"
```

**Key fields:** Session Title (title), Topic Area (select), Depth (select), Duration (number, minutes), Output Type (select), Date (date)

---

### Issues

Bug and issue tracker.

**Read:**
```bash
python agent.py "show open issues"
python agent.py "show S1 issues"
python agent.py "show bug type issues"
```

**Write:**
```bash
python agent.py "log issue: data.py crashes on missing column, severity S2 High, type Bug"
python agent.py "update issue: data.py crash, status Resolved"
python agent.py "update issue: data.py crash, severity S1 Critical"
```

**Key fields:** Issue (name), Status (select), Severity (select), Type (select), Description (text), Date (date)

---

### Ideas

Capture ideas quickly without worrying about structure.

**Read:**
```bash
python agent.py "show ideas"
python agent.py "show ideas in Projects area"
```

**Write:**
```bash
python agent.py "add idea: build a CLI dashboard for LifeHQ, area Projects"
python agent.py "update idea: CLI dashboard, status In Progress"
```

**Key fields:** Idea (name), Area (select), Status (select), Notes (text)

---

### Engagements

Tutoring, freelance, and client engagements.

**Read:**
```bash
python agent.py "show active engagements"
python agent.py "show tutoring engagements"
python agent.py "show engagements in AI domain"
```

**Key fields:** Engagement Name (title), Engagement Type (select), Domain (select), Status (select), Rate (number), Hours per Week (number), Total Revenue (number), Start Date (date), End Date (date)

*Currently read-only — update engagements directly in Notion.*

---

### Gym Sessions

Log your workouts.

**Read:**
```bash
python agent.py "show gym sessions"
python agent.py "show recent workouts"
python agent.py "show push day sessions"
```

**Write:**
```bash
python agent.py "log gym session: Push day, 60 min"
python agent.py "log gym session: Legs, 75 minutes, energy high"
```

**Key fields:** Session Name (title), Workout Type (select), Duration (number, minutes), Date (date), Notes (text)

---

### Gym Exercises

Your exercise library — browse exercises by muscle group, equipment, or difficulty.

**Read only:**
```bash
python agent.py "show gym exercises"
python agent.py "show chest exercises"
python agent.py "show exercises with dumbbells"
python agent.py "show hard exercises"
```

**Key fields:** Exercise (title), Muscle (select), Equipment (select), Difficulty (select), Sets (number), Reps (number), Last Weight (number), Personal Record (number)

---

### Swimming

Log swim sessions.

**Read:**
```bash
python agent.py "show swimming sessions"
python agent.py "show recent swims"
```

**Write:**
```bash
python agent.py "log swimming: freestyle, 30 laps, 45 min"
python agent.py "log swimming: backstroke, 20 laps, 30 min"
```

**Key fields:** Session Name (title), Stroke Type (select), Laps (number), Duration (number, minutes), Date (date), Notes (text)

---

### Identity Log

Track your identity state — how aligned you feel with your archetypes.

**Read:**
```bash
python agent.py "show identity log"
python agent.py "show recent identity entries"
```

**Write:**
```bash
python agent.py "log identity: Focused Builder, active"
python agent.py "log identity: feeling distracted today, conflicted state"
```

**Key fields:** Entry Name (title), Current State (select: Active/Dormant/Conflicted), Reflection (text), Date (date)

---

### Archetypes

Define and track your identity archetypes.

**Read:**
```bash
python agent.py "show archetypes"
```

**Write:**
```bash
python agent.py "create archetype: The Scholar"
python agent.py "update archetype: The Scholar, strength 4"
```

**Key fields:** Archetype (title), Strength (number), Status (select)

---

### Food Planner

Log meals and track nutrition.

**Read:**
```bash
python agent.py "show meals"
python agent.py "show today's meals"
python agent.py "show lunch meals"
```

**Write:**
```bash
python agent.py "log meal: chicken rice, lunch, 600 cal"
python agent.py "log meal: protein shake, snack, 250 cal"
python agent.py "update meal: chicken rice, calories 650"
```

**Key fields:** Meal (title), Meal Type (select), Calories (number), Date (date), Notes (text)

---

### Topics

Track knowledge areas and mastery levels.

**Read:**
```bash
python agent.py "show topics"
python agent.py "show beginner topics"
```

**Write:**
```bash
python agent.py "create topic: Graph Theory, mastery Beginner"
python agent.py "update topic: Graph Theory, mastery Intermediate"
```

**Key fields:** Topic (title), Mastery Level (select), Area (select), Notes (text)

---

### Problem Practice

Log coding problems, leetcode practice, etc.

**Read:**
```bash
python agent.py "show problems"
python agent.py "show easy problems"
python agent.py "show leetcode problems"
python agent.py "show unsolved problems"
```

**Write:**
```bash
python agent.py "log problem: Two Sum, Easy, leetcode, solved, 15 min"
python agent.py "log problem: LRU Cache, Medium, leetcode, partial, 45 min"
python agent.py "update problem: Two Sum, time taken 10"
```

**Key fields:** Problem Name (title), Difficulty (select), Source (select), Solved? (select), Mistake Type (select), Time Taken (number, minutes), Solution Notes (text), Revisit Date (date)

---

### Deliverables

Track milestones and deliverables tied to projects.

**Read:**
```bash
python agent.py "show deliverables"
python agent.py "show in-progress deliverables"
```

**Write:**
```bash
python agent.py "create deliverable: MVP demo, type Prototype, owner rj"
python agent.py "update deliverable: MVP demo, status Done"
```

**Key fields:** Deliverable (name), Status (status), Type (select), Owner (select), Definition of Done (text), Notes (text), Artifacts/Links (url)

---

### Training Programs

Define and track structured training programs for gym and swimming.

**Read:**
```bash
python agent.py "show training programs"
python agent.py "show active training programs"
```

**Write:**
```bash
python agent.py "create training program: Push Pull Legs, focus Strength, duration 12 weeks"
python agent.py "update training program: Push Pull Legs, status Completed"
```

**Key fields:** Program Name (name), Status (status), Focus (select), Duration Weeks (number), Start Date (date), End Date (date), Goal (text), Notes (text)

---

### Tech Modules

Track reusable tech components, libraries, and modules across projects.

**Read:**
```bash
python agent.py "show tech modules"
python agent.py "show modules in Backend category"
```

**Write:**
```bash
python agent.py "create tech module: auth-service, category Backend, stack Python,FastAPI"
python agent.py "update tech module: auth-service, status Production"
```

**Key fields:** Module (name), Status (status), Category (select), Stack (multi-select), Testing Level (select), Interface (text), Documentation (url), Repo / Path (url), Notes (text), Last Updated (date)

---

### Positioning Assets

Track career positioning assets — portfolio pieces, case studies, talks, etc.

**Read:**
```bash
python agent.py "show positioning assets"
python agent.py "show high impact positioning assets"
```

**Write:**
```bash
python agent.py "create positioning asset: ML pipeline case study, type Case Study, target use Portfolio"
python agent.py "update positioning asset: ML pipeline case study, status Published"
```

**Key fields:** Asset Name (name), Status (status), Asset Type (select), Target Use (select), Impact Level (select), Tags (multi-select), Proof Link (url), Notes (text), Last Updated (date)

---

## 6. Advisory Commands

These commands read your workspace and give you AI-powered recommendations. No data is modified.

```bash
# Get a prioritised suggestion for what to work on
python agent.py "what should i work on next"

# Ask for advice on a specific area
python agent.py "what should I focus on for financial_ml_lab"

# Full workspace overview
python agent.py --status

# See everything the agent can do
python agent.py "what can you do"
```

The `suggest` action reads your P0 projects, in-progress tasks, today's log, open issues, and recent study sessions — then makes a single concrete recommendation (not a large plan).

---

## 7. Teaching the Agent

### Teach it facts about you

```bash
python agent.py "remember that I finished the eval pipeline today"
python agent.py "note that financial_ml_lab deadline moved to May 14"
python agent.py "remember I prefer working on ML in the evenings"
```

These are saved as timestamped bullets in `context.md` and included in every future LLM call. After saving, you'll see the last 5 memory entries:

```
  ✓ Remembered: I finished the eval pipeline today

  Memory log (3 entries):
  - [2026-03-24] Started financial_ml_lab sprint
  - [2026-03-25] Shipped data pipeline v1
  - [2026-03-26] I finished the eval pipeline today
```

### How it learns your shorthand

The agent saves every successful command. After a few uses:
- `"the lab"` → `financial_ml_lab`
- `"fml"` → `financial_ml_lab`
- `"show tasks"` → your preferred filter settings

This happens automatically — no setup needed.

### Replay cache

If you repeat a command (e.g., `"show open tasks"` every morning), the agent recognises it and skips the LLM call entirely. Read commands replay silently. Write commands ask first.

---

## 8. Utility Commands

```bash
# Workspace dashboard — active projects, open tasks, today's log
python agent.py --status

# Force-refresh cached workspace data from Notion
python agent.py --refresh

# Show last 20 commands and whether they succeeded
python agent.py --history

# Interactive conversation mode
python agent.py --chat
```

---

## 9. Write Confirmation

Any command that **modifies** data in Notion requires confirmation before executing. There are two flows depending on the action type.

### Interactive field-filling (create/log actions)

When you **create a new entry** (project, task, log, session, etc.), the agent walks you through every field in the database — including relation fields. The LLM pre-fills whatever it understood from your command; you review and adjust each field.

```
⚡ Log gym session — fill fields (Enter=keep/skip, -=clear, q=abort)

    1.Push  2.Pull  3.Legs  4.Core  5.Full Body
  Session (title) *: [Push day] ▸
  Focus (select): [Push] ▸ 1
  Duration (mins) (number): [60] ▸
  Energy Level (select): (empty) ▸ 3
    1.Low  2.Medium  3.High
  Perceived Effort (select): [Hard] ▸
  Personal Record (checkbox): (empty) ▸ n
  Notes (text): (empty) ▸ felt good
  Date (date): [2026-03-29] ▸

  ── Relations ──

  Gym Exercises (→ gym_exercises)
    1. Bench Press
    2. Overhead Press
    3. Incline DB Press
    ...
    (enter numbers comma-separated, or type name to search, n=new)
  ▸ 1,3

⚡ Log gym session — summary
  Session:  Push day
  Focus:  Push
  Duration:  60
  ...
  Gym Exercises:  2 linked

Confirm? (y/n) → y
```

**Controls:**
| Input | Effect |
|-------|--------|
| `Enter` | Keep the pre-filled value, or skip if empty |
| `-` | Clear the field |
| `q` | Abort — nothing is written |
| Number (e.g. `2`) | Pick from the numbered options list |
| `1,3,5` | Select multiple (for multi-select or relation fields) |
| Text | Set the field to that text, or search relations by name |
| `y`/`n` | For checkbox fields |
| `today` | Shortcut for today's date |

**Relation fields** show a numbered list of existing entries from the target database. You can pick by number, search by typing a name, or skip. Multiple selections are comma-separated.

Two-way relations work from either side. For example, the Tasks↔Projects link can be set when creating a task (pick a project) or when creating a project (pick tasks). The full list of supported relations:

| When creating... | You can link to... |
|---|---|
| Project | Engagements, Topics, Tasks, Milestones (Deliverables), Tech Module, Positioning Assets |
| Task | Project, Engagements, Day (daily log), Study Sessions, Deliverables |
| Daily Log | Tasks, Study Sessions, Gym Sessions, Swimming Sessions, Identity Log, Food |
| Study Session | Topics Covered, Linked Tasks, Problem Practice, Daily Log |
| Issue | Project, Tasks, Deliverable |
| Gym Session | Gym Exercises, Daily Log, Training Programs |
| Swimming Session | Daily Log, Training Programs |
| Identity Log | Archetype, Daily Log |
| Archetype | Identity Log |
| Meal | Daily Log |
| Topic | Study Sessions, Problem Practice, Projects |
| Problem | Topic, Linked Project, Study Sessions |
| Deliverable | Project, Tasks, Dependencies (other deliverables), Positioning Assets |
| Training Program | Gym Sessions, Swimming Sessions |
| Tech Module | Projects, Dependencies (other tech modules) |
| Positioning Asset | Project, Deliverables, Engagements |

**Note:** Ideas Inbox has no relation fields (its "Linked Project" is a text field).

The title field (marked with `*`) is required. If you skip it, you'll be re-prompted.

### Simple y/n confirmation (update actions)

Update and complete actions (e.g. `update_project`, `complete_task`) show a compact preview and ask for `y/n`:

```
⚡ Update project
  Project:  financial_ml_lab
  Status:  Polish

Confirm? (y/n) →
```

Type `y` or Enter to proceed, `n` to abort.

### Relation editing on updates

You can add or edit relation links on any update action by mentioning what you want to link. For example:

```bash
python agent.py "add tasks to today's daily log"
python agent.py "link project financial_ml_lab to this deliverable"
```

The agent shows an interactive relation picker — a numbered list of entries from the target database, with smart defaults (e.g. tasks exclude completed ones, projects show only active/building). You can:
- Pick by number (e.g. `1,3,5` for multiple)
- Type a name to search (live Notion API autocomplete)
- Press Enter to skip

```
⚡ Update daily log — pick relations

  Tasks (→ tasks)
    1. Fix auth bug                  Due: 2026-03-30
    2. Write evaluation harness      Due: 2026-04-01
    3. Deploy staging                Due: 2026-04-02
    (enter numbers comma-separated, or type name to search)
  ▸ 1,2

  ── Summary ──
  Tasks:  2 linked

Confirm? (y/n) → y
```

**Read-only commands** (show, list, query) execute immediately with no confirmation.

---

## 10. Tips & Tricks

### Be natural
You don't need exact syntax. All of these work:
```bash
python agent.py "show me my P0 projects"
python agent.py "what are my top priority projects"
python agent.py "list projects with P0 priority"
```

### Use chat mode for multi-step work
```bash
python agent.py --chat
```
```
you → show open tasks
you → complete the first one
you → now add a new task: review PR, due tomorrow
you → show tasks again
```

### Quick morning routine
```bash
python agent.py --status                              # see where you left off
python agent.py "what should i work on next"          # get a recommendation
python agent.py "add daily log: deep work, energy 3"  # start today's log
```

### Quick end-of-day
```bash
python agent.py "update today's log: energy 4, focus 3"
python agent.py "remember that I shipped the data pipeline today"
```

### Filtering with dates
```bash
python agent.py "show tasks due this week"
python agent.py "show study sessions from last 3 days"
python agent.py "show logs from March"
```

### Number comparisons
```bash
python agent.py "show logs where energy is at least 4"
python agent.py "show sessions longer than 60 minutes"
```

---

## 11. Setup

### Prerequisites
- Python 3.10+
- [Ollama](https://ollama.ai) installed and running
- A Notion integration token with access to your LifeHQ databases

### Installation

```bash
# 1. Navigate to the project
cd "notion-agent"

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Create your .env file with your Notion token
echo "NOTION_TOKEN=secret_your_token_here" > .env

# 4. Install and start Ollama
brew install ollama            # macOS
brew services start ollama
ollama pull qwen2.5:14b        # ~9GB download

# 5. Verify everything works
python agent.py --status
python agent.py "show all P0 projects"
```

### Dependencies
- `requests` — HTTP calls to Notion API
- `python-dotenv` — loads `.env` file
- `rich` — terminal UI (tables, spinners, colours)
- `notion-client` — listed but shadowed by local stub; all real API calls use raw `requests`

---

## 12. Configuration

All settings can be overridden via `.env` or shell environment variables:

| Variable | Default | What it controls |
|---|---|---|
| `NOTION_TOKEN` | *(required)* | Your Notion integration token |
| `OLLAMA_MODEL` | `qwen2.5:14b` | Which Ollama model to use |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server address |
| `CACHE_TTL` | `3600` | How often workspace cache refreshes (seconds) |
| `MEMORY_MAX` | `40` | Max commands kept in history file |
| `PROMPT_EXAMPLES` | `10` | How many past commands injected per LLM call |

### Changing the model

```bash
# In .env
OLLAMA_MODEL=llama3:8b

# Or as a one-off
OLLAMA_MODEL=mistral python agent.py "show projects"
```

Smaller models are faster but less accurate at parsing complex commands.

---

## 13. Troubleshooting

### "Connection refused" or Ollama errors
Ollama isn't running. Start it:
```bash
brew services start ollama
# or
ollama serve
```

### "Project not found: ..."
The agent does fuzzy matching on project names. If it can't find a match:
- Check `python agent.py "show all projects"` for the exact name
- Use the exact name from the output

### Commands are slow (>6 seconds)
The bottleneck is always the LLM. Options:
- Use a smaller model: `OLLAMA_MODEL=qwen2.5:7b`
- Repeated commands are instant (replay cache kicks in)
- Use `--chat` mode so workspace only loads once

### "No daily log entry for today"
You need to create one before updating:
```bash
python agent.py "add daily log for today: deep work, energy 3"
```

### context.md warning about tokens
Your memory log has grown large. Open `context.md` and delete old `- [date] ...` entries from the `## Memory Log` section.

### Agent doesn't understand my command
- Try rephrasing more explicitly
- Use `--chat` mode for better context
- Check `python agent.py "what can you do"` for supported commands
- The agent gets better the more you use it (few-shot learning from your history)
