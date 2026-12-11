# notion-agent — Action Cascade Flowcharts

> **Spec. Not implemented.** Every decision here should be deterministic code, not LLM judgement.
> The LLM's only job is parsing intent into an action + fields. Everything after that follows these rules.

## Global invariants

| # | Rule | Applies to |
|---|---|---|
| G1 | Daily Log is the spine. Every dated write links to today's row. | all writes |
| G2 | Never create a second Daily Log row for an existing date. | `add_daily_log` |
| G3 | Infer links silently when confident. Prompt only on real ambiguity. | all writes |
| G4 | Cascade upward: finishing a child checks whether its parent is now finished. | tasks, deliverables |
| G5 | A referenced entity that doesn't exist → offer to create it, never fail silently. | all relations |
| G6 | Default date = today. Default status = the DB's own default. | all creates |
| G7 | On fuzzy title match >1 hit, show the list and ask. Never pick the first. | all updates |
| G8 | Writes are confirmed. Reads never are. | all |

---

## 0. `ensure_today_log()` — universal subroutine

Called first by every write below. Returns a page_id.

```mermaid
flowchart TD
    A[write action begins] --> B{Daily Log row<br/>exists for today?}
    B -- yes --> C[return existing page_id]
    B -- no --> D[create row: Date = today<br/>Day Type / Mood left empty]
    D --> E[return new page_id]
    C --> F[caller links itself to this row]
    E --> F
```

---

## 1. `resolve_entity(db, name)` — universal subroutine

Used whenever the LLM names a project, topic, exercise, etc.

```mermaid
flowchart TD
    A["resolve_entity(db, name)"] --> B[title-contains query]
    B --> C{hits}
    C -- 0 --> D{db allows<br/>auto-create?}
    D -- yes --> E[prompt: create it?]
    D -- no --> F[return null, warn]
    E -- yes --> G[create minimal row<br/>return id]
    E -- no --> F
    C -- 1 --> H[return that id]
    C -- "2+" --> I[show numbered list<br/>user picks]
    I --> H
```

---

## 2. `add_task`

```mermaid
flowchart TD
    A[add task] --> B{due date given?}
    B -- no --> C[default = today]
    B -- yes --> D{due == today?}
    C --> D
    D -- no --> E[create task, no Day link]
    D -- yes --> F["ensure_today_log()"]
    F --> G[create task, Day -. today]
    E --> H{priority given?}
    G --> H
    H -- no --> I[default P2 - Important]
    H -- yes --> J{project named?}
    I --> J
    J -- yes --> K["resolve_entity(projects)"]
    J -- no --> L{title matches an<br/>active project prefix?}
    L -- yes --> K
    L -- no --> M[leave unlinked]
    K --> N{project Status<br/>== Planned?}
    N -- yes --> O[prompt: bump to Building?]
    N -- no --> P[done]
    M --> P
    O --> P
```

---

## 3. `complete_task`

```mermaid
flowchart TD
    A[complete task] --> B["resolve_entity(tasks)"]
    B --> C[Status = Done]
    C --> D["ensure_today_log()"]
    D --> E{already linked<br/>to a Day?}
    E -- no --> F[link Day -. today]
    E -- yes --> G[keep original Day]
    F --> H{linked to a Deliverable?}
    G --> H
    H -- no --> I[done]
    H -- yes --> J{sibling tasks<br/>all Done?}
    J -- no --> I
    J -- yes --> K[prompt: ship Deliverable?]
    K -- no --> I
    K -- yes --> L[Deliverable = Done]
    L --> M{all Deliverables on<br/>parent Project Done?}
    M -- no --> I
    M -- yes --> N[prompt: Project = Complete?]
    N --> I
```

---

## 4. `add_daily_log` — dedupe guard

```mermaid
flowchart TD
    A[add daily log] --> B{row exists<br/>for that date?}
    B -- no --> C[create it]
    B -- yes --> D[switch to update on existing row]
    D --> E{field already filled?}
    E -- no --> F[fill it]
    E -- yes --> G[show old vs new, ask]
    F --> H[done]
    G --> H
    C --> H
```

---

## 5. `log_study_session`

```mermaid
flowchart TD
    A[log study session] --> B["ensure_today_log()"]
    B --> C[create session, Daily Log -. today]
    C --> D{duration given?}
    D -- no --> E[prompt for minutes]
    D -- yes --> F{topic named?}
    E --> F
    F -- no --> G[prompt: pick Topic or skip]
    F -- yes --> H["resolve_entity(topics)"]
    G --> H
    H --> I[link Topics Covered]
    I --> J{Topic Status<br/>== Not Started?}
    J -- yes --> K[set Status = Learning]
    J -- no --> L{open task matches<br/>this topic?}
    K --> L
    L -- yes --> M[prompt: link to that task?]
    L -- no --> N[done]
    M --> N
```

---

## 6. `log_gym_session` — plus the data model fix

**The current model is broken.** `Gym Exercises` is a *library* — 80 rows, Bench Press,
Squat. Linking a Session straight to it records *which* exercises you did, but there is
nowhere for **the numbers**, which are the only thing that matters. Weight and reps change
every single session.

The missing piece is the row in between.

```mermaid
flowchart LR
    S["Gym Sessions<br/>one row per workout<br/>date / duration / focus / energy"]
    E["Exercise Entries  &lt;-- NEW<br/>one row per exercise per session<br/>sets / reps / weight / RPE"]
    L["Exercise Library<br/>renamed from Gym Exercises<br/>static: name / muscle / equipment"]
    S -->|has many| E
    E -->|is one of| L
```

Keep all 80 rows — they become a reference you never edit again. `Exercise Entries` is
where logging happens, and it is what makes *"bench press, last 5 sessions"* answerable.

```mermaid
flowchart TD
    A[log gym session] --> B["ensure_today_log()"]
    B --> C[create Session, Daily Log -. today]
    C --> D[loop: next exercise]
    D --> E["resolve_entity(exercise_library)"]
    E --> F[fetch last entry for<br/>this exercise + show numbers]
    F --> G[prompt sets / reps / weight]
    G --> H[create Exercise Entry<br/>link Session + Library]
    H --> I{another exercise?}
    I -- yes --> D
    I -- no --> J[print session summary<br/>vs last session]
```

---

## 7. `log_swimming`

```mermaid
flowchart TD
    A[log swim] --> B["ensure_today_log()"]
    B --> C[create row, Daily Log -. today]
    C --> D{laps + duration given?}
    D -- no --> E[prompt for both]
    D -- yes --> F[prompt: energy / effort / breathing]
    E --> F
    F --> G[done]
```

---

## 8. `log_meal`

Food Planner is a **library of meals**, not a daily food log. Logging what you ate today
means linking an existing meal to today's log, not creating a new meal row.

```mermaid
flowchart TD
    A[log meal] --> B{meal exists<br/>in Food Planner?}
    B -- yes --> C["ensure_today_log()"]
    B -- no --> D[prompt: add to library?]
    D -- yes --> E[create meal row<br/>type / time / effort / category]
    D -- no --> F[abort]
    E --> C
    C --> G[link meal -. today's Daily Log]
    G --> H[done]
```

---

## 9. `log_investment` — currently unhandled

This is the only database you actually use (101 rows, active). It has no handler.

```mermaid
flowchart TD
    A[log investment] --> B{instrument named?}
    B -- no --> C[prompt: SIP / Gold ETF / PPF /<br/>RD / NSC / FD / PO-MIS]
    B -- yes --> D{amount + date given?}
    C --> D
    D -- no --> E[prompt for both]
    D -- yes --> F[derive Quarter from date]
    E --> F
    F --> G{date in the past?}
    G -- yes --> H[Status = Completed]
    G -- no --> I[Status = Planned]
    H --> J[create row]
    I --> J
    J --> K[print: month-to-date total]
```

---

## 10. `add_idea`

```mermaid
flowchart TD
    A[add idea] --> B[create row, no confirmation]
    B --> C{area given?}
    C -- no --> D[leave empty - capture speed wins]
    C -- yes --> E[set Area]
    D --> F[done]
    E --> F
```

Ideas are capture-first. Never interrogate on an idea. Fields can be filled later.

---

## 11. `create_project`

```mermaid
flowchart TD
    A[create project] --> B[Status = Planned<br/>Tier default = Micro]
    B --> C{first milestone described?}
    C -- yes --> D[create Deliverable, link it]
    C -- no --> E[prompt: add one now?]
    E -- yes --> D
    E -- no --> F{Topics implied by domain?}
    D --> F
    F -- yes --> G[link Topics relation]
    F -- no --> H[done]
    G --> H
```

---

## 12. `update_project` — status transitions

```mermaid
flowchart TD
    A[update project status] --> B{new status}
    B -- Building --> C{has at least<br/>one Deliverable?}
    C -- no --> D[warn: no milestone defined]
    C -- yes --> E[apply]
    B -- Complete --> F{all Deliverables Done?}
    F -- no --> G[list the open ones, confirm anyway?]
    F -- yes --> E
    B -- Planned --> E
    D --> E
    G --> E
```

---

## 13. `suggest` — "what should I work on"

```mermaid
flowchart TD
    A[suggest] --> B[load context.md priorities]
    B --> C{any task due today<br/>or overdue?}
    C -- yes --> D[return the highest-priority one]
    C -- no --> E{any task on a<br/>Building project?}
    E -- yes --> F[return highest-priority one]
    E -- no --> G{goal 1 in context.md<br/>has an open task?}
    G -- yes --> H[return it]
    G -- no --> I[return: no next action defined.<br/>Name one.]
    D --> J[print ONE action, max 5 lines]
    F --> J
    H --> J
    I --> J
```

Never return a list. Never return a plan. One action.

---

## 14. `--eod` — end of day rollup

```mermaid
flowchart TD
    A["agent.py --eod"] --> B["ensure_today_log()"]
    B --> C[gather all rows linked<br/>to today's log]
    C --> D{anything linked?}
    D -- no --> E[print: nothing logged today]
    D -- yes --> F[one-line summary:<br/>tasks / study / gym / swim / meals]
    F --> G{Day Type + Mood set?}
    G -- no --> H[prompt for both]
    G -- yes --> I[done]
    E --> G
    H --> I
```

---

## 15. `--weekly` — Sunday review

```mermaid
flowchart TD
    A["agent.py --weekly"] --> B[last 7 Daily Log rows]
    B --> C[count: tasks done / study hrs /<br/>gym / swim / investments]
    C --> D{any task overdue >14d?}
    D -- yes --> E[list them: close or delete?]
    D -- no --> F{any project Building<br/>with no task touched<br/>in 14d?}
    E --> F
    F -- yes --> G[flag it as stalled]
    F -- no --> H[print summary]
    G --> H
```

---

## Implementation checklist

| # | Rule |
|---|---|
| 1 | `ensure_today_log()` exists and every write calls it |
| 2 | `resolve_entity()` exists and every relation goes through it |
| 3 | `add_daily_log` on an existing date becomes an update |
| 4 | Task due today auto-links to today's log |
| 5 | Last task on a Deliverable → prompt to ship |
| 6 | Last Deliverable on a Project → prompt to complete |
| 7 | Study session sets Topic from Not Started to Learning |
| 8 | Gym writes to `Exercise Entries`, never the Library |
| 9 | Gym shows last session's numbers before prompting |
| 10 | Meals link an existing library row, never duplicate it |
| 11 | `log_investment` handler built — derive Quarter, derive Status |
| 12 | Ideas capture with zero prompts |
| 13 | `suggest` returns exactly one action |
| 14 | `--eod` and `--weekly` added to `agent.py` |

---

# 16. `after_any_write()` — THE MASTER DECISION TREE

**This runs after every single successful write to any database, no exceptions.**
It is the thing that stops the agent having to decide what to do next. The individual
flows above create the row; this decides everything that follows from it.

Run the gates in order. Each gate either does its work or falls through. Never skip ahead.

```mermaid
flowchart TD
    W[write succeeded on row R in db D] --> G1

    G1{"GATE 1 — SPINE<br/>does D carry a date?"}
    G1 -- yes --> G1a{"R has a Daily Log link?"}
    G1a -- no --> G1b["ensure_today_log()<br/>link R -. that row"]
    G1a -- yes --> G2
    G1b --> G2
    G1 -- no --> G2

    G2{"GATE 2 — RELATIONS<br/>any inferable relation<br/>field still empty?"}
    G2 -- yes --> G2a["resolve_entity() per field<br/>confident -> link silently<br/>ambiguous -> queue ONE prompt"]
    G2a --> G3
    G2 -- no --> G3

    G3{"GATE 3 — DERIVED<br/>Quarter / Week / Month<br/>computable from a date?"}
    G3 -- yes --> G3a[compute and set them]
    G3a --> G4
    G3 -- no --> G4

    G4{"GATE 4 — CHILD TO PARENT<br/>did R reach a terminal status?"}
    G4 -- yes --> G4a{"all siblings under<br/>R's parent terminal?"}
    G4a -- yes --> G4b[prompt ONCE to close parent<br/>then re-enter GATE 4 on the parent]
    G4a -- no --> G5
    G4b --> G4
    G4 -- no --> G5

    G5{"GATE 5 — PARENT TO CHILD<br/>did R's own status change?"}
    G5 -- yes --> G5a["apply status rules table below"]
    G5a --> G6
    G5 -- no --> G6

    G6{"GATE 6 — FIRST TOUCH<br/>is this the first activity<br/>on a Paused / Not Started parent?"}
    G6 -- yes --> G6a[bump parent to its active state<br/>Paused -> Building, Not Started -> Learning]
    G6a --> G7
    G6 -- no --> G7

    G7{"GATE 7 — GOAL ALIGNMENT<br/>does R belong to a project<br/>named in context.md goals?"}
    G7 -- yes --> G7a[mark it as goal-advancing<br/>surface in next --eod]
    G7a --> G8
    G7 -- no --> G7b{"is R on a P3 / Paused item?"}
    G7b -- yes --> G7c["say once: this is backlog work,<br/>goal 1 is term 2. continue?"]
    G7b -- no --> G8
    G7c --> G8

    G8{"GATE 8 — STALENESS<br/>anything Building or In progress<br/>untouched 14+ days?"}
    G8 -- yes --> G8a[list them, offer Pause]
    G8a --> G9
    G8 -- no --> G9

    G9["GATE 9 — PERSIST<br/>append action to memory.jsonl<br/>invalidate workspace.py cache for D"]
    G9 --> G10

    G10{"GATE 10 — CONTEXT DRIFT<br/>did this change a goal,<br/>deadline, or project status?"}
    G10 -- yes --> G10a[print the context.md line<br/>that is now wrong + propose edit]
    G10 -- no --> END([return to user])
    G10a --> END
```

---

## Terminal status by database

Gate 4 needs to know what "finished" means in each table.

| Database | Terminal | Active | Parent to roll up into |
|---|---|---|---|
| tasks | Done | In progress | Deliverable, else Project |
| deliverables | Done | In progress | Project |
| tech_modules | Retired | Active | Project |
| positioning_assets | Live | In progress | — |
| projects | Shipped, Paused | Building, Active | — |
| topics | Mastered | Learning, Revising | — |
| investments | Completed | Planned | — |
| study_sessions | n/a — always terminal on create | — | Topic |
| gym_sessions, swimming, exercise_entries | n/a — always terminal on create | — | Daily Log |
| ideas, food_planner, archetypes | n/a — library rows, no lifecycle | — | — |

---

## Status transition rules (Gate 5)

| db | change | side effect |
|---|---|---|
| projects | → Building | require ≥1 Deliverable; create one if none |
| projects | → Shipped | all Deliverables Done, else list the open ones |
| projects | → Paused | set every open child task to P3 · Backlog |
| projects | → Paused | never auto-archive children — Paused is reversible |
| deliverables | → Done | re-enter Gate 4 on parent Project |
| deliverables | → In progress | parent Project Paused? bump to Building |
| tasks | → Done | stamp Daily Log; re-enter Gate 4 |
| tasks | → In progress | parent Project Paused? bump to Building |
| topics | first study_session | Not Started → Learning |
| topics | 3+ sessions logged | offer Learning → Revising |
| investments | date passes | Planned → Completed on next run |

---

## Per-database trigger matrix

What to check when *anything* happens in each table. Gate numbers refer to the master tree.

| Write in… | Always check | Gates that fire |
|---|---|---|
| tasks | today-link, project link, priority default, parent rollup | 1,2,4,5,6,7,9 |
| deliverables | project link, sibling tasks, project status | 2,4,5,6,9,10 |
| projects | has a deliverable, child priorities, context.md goal list | 5,8,9,10 |
| daily_log | dedupe on date, Day Type + Mood filled | 3,8,9 |
| study_sessions | today-link, topic link, topic status bump | 1,2,6,7,9 |
| topics | session count, subdomain filled | 5,9 |
| exercise_entries | session link, library link, last-session comparison | 1,2,9 |
| gym_sessions | today-link, has ≥1 entry | 1,2,8,9 |
| swimming | today-link | 1,3,9 |
| food_planner | library row exists, today-link on the *log*, not the library | 1,2,9 |
| investments | Quarter derived, Status from date, month-to-date total | 3,5,9 |
| ideas | nothing — capture only | 9 |
| identity_log | today-link, archetype link | 1,2,9 |
| tech_modules | project link | 2,4,9 |
| positioning_assets | project link, status honesty | 2,5,8,9 |

---

## Hard stops

The agent must refuse rather than guess:

1. **Two Daily Log rows for one date** — always an update, never a create.
2. **Deleting anything** — archive only, and only when rj says so by name.
3. **Resurrecting a Paused project** without rj naming it. The Feb 2026 archive
   happened on purpose.
4. **Writing to the Exercise Library** during a workout log.
5. **Creating a project** that duplicates an existing title. Fuzzy-match first.
6. **More than one clarifying prompt per command.** Queue them, ask the most
   load-bearing one, default the rest.

## Prompt budget

One command should cost at most one question. If Gates 2, 4 and 6 all want to ask
something, pick the one that changes the data most and silently default the others —
then report what was defaulted in a single line at the end.
