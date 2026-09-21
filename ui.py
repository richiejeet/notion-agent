"""
Rich-powered display layer for notion-agent.
All terminal output goes through this module.
"""
from contextlib import contextmanager

from rich.console import Console
from rich.rule import Rule
from rich.table import Table
from rich.text import Text
from rich.panel import Panel
from rich import box

console = Console(highlight=False)

# ── Style maps ────────────────────────────────────────────────────────────────

_STATUS_STYLE = {
    "Building": "bold yellow",
    "Shipped":  "bold green",
    "Planned":  "steel_blue1",
    "Active":   "bold cyan",
    "Paused":   "dim",
    "Idea":     "dim cyan",
    "Polish":   "magenta",
    "Next":     "yellow",
}

_PRIORITY_STYLE = {
    "P0 \u00b7 Now":     "bold red",
    "P1 \u00b7 Next":    "dark_orange",
    "P2 \u00b7 Later":   "cyan",
    "P3 \u00b7 Backlog": "dim",
}

_TASK_STATUS_STYLE = {
    "In progress": "bold yellow",
    "Next":        "cyan",
    "Inbox":       "dim",
    "Waiting":     "dim red",
    "Done":        "bold green",
}

_MOOD_STYLE = {
    "Up":      "bold green",
    "OK":      "cyan",
    "Low":     "yellow",
    "Anxious": "dark_orange",
    "Angry":   "bold red",
    "Numb":    "dim",
}


def _styled(text: str, style_map: dict, fallback: str = "") -> Text:
    t = Text(text or "—")
    t.stylize(style_map.get(text, fallback))
    return t


# ── Primitives ────────────────────────────────────────────────────────────────

@contextmanager
def spinner(msg: str):
    with console.status(f"[bold cyan]{msg}[/]", spinner="dots"):
        yield


def rule(title: str = "") -> None:
    console.print(Rule(f" {title} " if title else "", style="dim"))


def success(msg: str, url: str = "") -> None:
    line = f"[bold green]✓[/]  {msg}"
    if url:
        line += f"\n   [dim link={url}]{url}[/]"
    console.print(line)


def error(msg: str) -> None:
    console.print(f"[bold red]✗[/]  {msg}")


def warn(msg: str) -> None:
    console.print(f"[yellow]![/]  {msg}")


def info(msg: str) -> None:
    console.print(f"[dim]{msg}[/]")


def matched(label: str, name: str) -> None:
    console.print(f"   [dim]matched →[/] [bold]{name}[/]")


def print_action(action: dict) -> None:
    """One-liner summary of the parsed LLM action (replaces raw JSON dump)."""
    act = action.get("action", "unknown")
    parts: list[str] = [f"[dim cyan]{act}[/]"]

    for nk in ("project_name", "task_name", "issue_name", "idea_name",
                "archetype_name", "meal_name", "topic_name", "problem_name",
                "deliverable_name", "training_program_name",
                "tech_module_name", "positioning_asset_name"):
        if action.get(nk):
            parts.append(f"[dim]{nk.replace('_', ' ')}=[/][italic]{action[nk]}[/]")
    if action.get("filters"):
        fstr = "  ".join(f"[dim]{k}=[/]{v}" for k, v in action["filters"].items())
        parts.append(fstr)
    if action.get("fact"):
        parts.append(f"[dim]fact=[/][italic]{action['fact']}[/]")
    if action.get("updates"):
        ustr = "  ".join(f"[dim]{k}→[/]{v}" for k, v in action["updates"].items())
        parts.append(ustr)
    if action.get("fields"):
        f = action["fields"]
        name_val = (
            f.get("Project") or f.get("Task") or f.get("Name")
            or f.get("Idea") or f.get("Session Title") or f.get("Issue")
            or f.get("Session Name") or f.get("Exercise") or f.get("Entry Name")
            or f.get("Archetype") or f.get("Meal") or f.get("Topic")
            or f.get("Problem Name") or f.get("Engagement Name")
            or f.get("Deliverable") or f.get("Program Name")
            or f.get("Module") or f.get("Asset Name") or ""
        )
        if name_val:
            parts.append(f"[dim]name=[/][italic]{name_val}[/]")

    console.print("  " + "  [dim]·[/]  ".join(parts))
    console.print()


_WRITE_LABELS = {
    "update_project":    "Update project",
    "create_project":    "Create project",
    "create_task":       "Create task",
    "complete_task":     "Complete task",
    "update_task":       "Update task",
    "add_daily_log":     "Add daily log entry",
    "update_daily_log":  "Update today's log",
    "log_study_session": "Log study session",
    "log_issue":         "Log issue",
    "update_issue":      "Update issue",
    "add_idea":          "Capture idea",
    "update_idea":       "Update idea",
    "log_gym_session":   "Log gym session",
    "log_swimming":      "Log swimming session",
    "log_identity":      "Log identity state",
    "create_archetype":  "Create archetype",
    "update_archetype":  "Update archetype",
    "log_meal":          "Log meal",
    "update_meal":       "Update meal",
    "create_topic":      "Create topic",
    "update_topic":      "Update topic",
    "log_problem":               "Log problem",
    "update_problem":            "Update problem",
    "create_deliverable":        "Create deliverable",
    "update_deliverable":        "Update deliverable",
    "create_training_program":   "Create training program",
    "update_training_program":   "Update training program",
    "create_tech_module":        "Create tech module",
    "update_tech_module":        "Update tech module",
    "create_positioning_asset":  "Create positioning asset",
    "update_positioning_asset":  "Update positioning asset",
    "update_context":            "Update agent context",
}


def confirm(action: dict) -> bool:
    """Show a preview of a write action and ask for y/n approval."""
    act = action.get("action", "unknown")

    label = _WRITE_LABELS.get(act, act)
    lines: list[str] = []

    for nk, label in [("project_name", "Project"), ("task_name", "Task"),
                       ("issue_name", "Issue"), ("idea_name", "Idea"),
                       ("archetype_name", "Archetype"), ("meal_name", "Meal"),
                       ("topic_name", "Topic"), ("problem_name", "Problem"),
                       ("deliverable_name", "Deliverable"),
                       ("training_program_name", "Training Program"),
                       ("tech_module_name", "Tech Module"),
                       ("positioning_asset_name", "Positioning Asset")]:
        if action.get(nk):
            lines.append(f"  [dim]{label}:[/]  [bold]{action[nk]}[/]")

    if action.get("fact"):
        lines.append(f"  [dim]Will append to context.md:[/]")
        lines.append(f"  [italic]- [{__import__('datetime').date.today().isoformat()}] {action['fact']}[/]")

    for section in ("updates", "fields"):
        for k, v in (action.get(section) or {}).items():
            val = v if not isinstance(v, list) else ", ".join(str(x) for x in v)
            lines.append(f"  [dim]{k}:[/]  {val}")

    console.print(f"\n[bold yellow]⚡ {label}[/]")
    for line in lines:
        console.print(line)
    console.print()

    try:
        answer = console.input("[bold]Confirm?[/] [dim](y/n)[/] → ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        console.print()
        return False

    return answer in ("y", "yes", "")


def print_timing(stages: dict[str, float]) -> None:
    """Display per-stage timings as a single dim footer line."""
    parts = []
    for label, secs in stages.items():
        if label == "total":
            parts.append(f"[bold dim]total {secs:.1f}s[/]")
        else:
            parts.append(f"[dim]{label} {secs:.1f}s[/]")
    console.print("  [dim]⏱[/]  " + "  [dim]·[/]  ".join(parts))
    console.print()


def print_suggestion(text: str) -> None:
    """Display a free-text AI suggestion in a styled panel."""
    console.print(Panel(
        text,
        title="[bold cyan]suggestion[/]",
        border_style="cyan",
        padding=(1, 2),
    ))
    console.print()


# ── Streaming helpers ─────────────────────────────────────────────────────────
# These write directly to console.file (bypassing Rich markup) so individual
# tokens can be flushed without flickering or buffering artefacts.

def stream_start(dim: bool = True) -> None:
    """Print the stream indent before the first token arrives."""
    console.file.write("  \033[2m↳ \033[0m" if not dim else "  \033[2m")
    console.file.flush()


def stream_token(token: str) -> None:
    """Write one token during streaming. Styling is set by stream_start."""
    console.file.write(token)
    console.file.flush()


def stream_end() -> None:
    """Reset ANSI styling and add a trailing newline after streaming completes."""
    console.file.write("\033[0m\n")
    console.file.flush()


# ── Replay cache display ──────────────────────────────────────────────────────

def print_replay_preview(action: dict, cached_cmd: str) -> None:
    """Show the cached action that is about to be replayed."""
    act = action.get("action", "unknown")
    console.print(
        f"\n  [dim]⚡ cache hit[/]  [cyan]{act}[/]"
        f"  [dim](original:[/] {cached_cmd!r}[dim])[/]"
    )
    if action.get("project_name"):
        console.print(f"  [dim]project:[/]  {action['project_name']}")
    if action.get("task_name"):
        console.print(f"  [dim]task:[/]     {action['task_name']}")
    for section in ("updates", "fields", "filters"):
        for k, v in (action.get(section) or {}).items():
            val = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
            console.print(f"  [dim]{k}:[/]  {val}")
    console.print()


def chat_header(model: str) -> None:
    """Banner shown when entering --chat mode."""
    console.print()
    console.print(Rule(f"  notion-agent  ·  {model}  ", style="bold cyan"))
    console.print(
        "  [dim]Type naturally.  "
        "[cyan]/status[/]  [cyan]/refresh[/]  [cyan]/history[/]  [cyan]/exit[/]  "
        "to run special commands.[/]"
    )
    console.print()


def chat_input() -> str:
    """Styled input prompt for chat mode. Raises EOFError / KeyboardInterrupt on exit."""
    return console.input("[bold cyan]▸[/] ").strip()


def print_generic_list(entries: list[dict], title: str = "") -> None:
    """
    Fallback display for auto-generated database handlers that don't have
    a dedicated formatter yet. Shows the first non-internal string field as
    the name and up to 3 other fields inline.
    """
    if not entries:
        warn("No entries found.")
        return

    label = title or f"{len(entries)} entries"
    rule(label)

    for entry in entries:
        # Find the name: first non-internal string value under ~100 chars
        name = next(
            (
                v for k, v in entry.items()
                if not k.startswith("_") and isinstance(v, str) and 0 < len(v) < 100
            ),
            "(untitled)",
        )
        # Remaining fields (skip internal keys and the name value itself)
        rest = {
            k: v for k, v in entry.items()
            if not k.startswith("_") and v not in (None, "", [], name)
        }

        line = Text()
        line.append(f"  {name}", style="bold")
        for k, v in list(rest.items())[:3]:
            val = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
            line.append(f"  [dim]{k}:[/] {val}")
        console.print(line)

    console.print()


def chat_timing(llm_s: float, notion_s: float | None = None) -> None:
    """Compact timing line for chat mode (no workspace time since it's loaded once)."""
    parts = [f"[dim]llm {llm_s:.1f}s[/]"]
    if notion_s is not None:
        parts.append(f"[dim]notion {notion_s:.1f}s[/]")
    console.print("  [dim]⏱[/]  " + "  [dim]·[/]  ".join(parts))
    console.print()


# ── Project formatting ────────────────────────────────────────────────────────

def _priority_short(p: str) -> Text:
    short = p.split("\u00b7")[0].strip() if p else "—"  # "P0 · Now" → "P0"
    return _styled(short, {
        "P0": "bold red",
        "P1": "dark_orange",
        "P2": "cyan",
        "P3": "dim",
    })


def print_projects(projects: list[dict], title: str = "") -> None:
    if not projects:
        warn("No projects found.")
        return

    label = title or f"{len(projects)} project(s)"
    rule(label)

    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("name",   style="bold", no_wrap=False, max_width=42)
    tbl.add_column("status", no_wrap=True)
    tbl.add_column("prio",   no_wrap=True)
    tbl.add_column("domain", style="dim", no_wrap=True)
    tbl.add_column("url",    style="dim", no_wrap=True)

    for p in projects:
        name   = p.get("Project", "(untitled)")
        status = p.get("Status", "—")
        prio   = p.get("Priority", "—")
        domain = p.get("Domain", "—")
        url    = p.get("_url", "")
        short_url = url.split("/")[-1][:40] if url else ""

        tbl.add_row(
            name,
            _styled(status, _STATUS_STYLE),
            _priority_short(prio),
            domain,
            f"[link={url}]{short_url}[/]" if url else "",
        )

    console.print(tbl)


# ── Task formatting ───────────────────────────────────────────────────────────

def print_tasks(tasks: list[dict], title: str = "") -> None:
    if not tasks:
        warn("No tasks found.")
        return

    label = title or f"{len(tasks)} task(s)"
    rule(label)

    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("name",   style="bold", no_wrap=False, max_width=44)
    tbl.add_column("status", no_wrap=True)
    tbl.add_column("area",   style="dim", no_wrap=True)
    tbl.add_column("due",    style="dim", no_wrap=True)

    for t in tasks:
        name   = t.get("Task", "(untitled)")
        status = t.get("Status", "—")
        area   = ", ".join(t.get("Area", [])) or "—"
        due    = t.get("Due", "")
        tbl.add_row(
            name,
            _styled(status, _TASK_STATUS_STYLE),
            area,
            due or "—",
        )

    console.print(tbl)


# ── Daily log formatting ──────────────────────────────────────────────────────

def print_logs(logs: list[dict], title: str = "") -> None:
    if not logs:
        warn("No log entries found.")
        return

    label = title or f"Last {len(logs)} daily log entries"
    rule(label)

    for log in logs:
        name   = log.get("Name", "—")
        dt     = log.get("Day Type", "—")
        energy = log.get("Energy (1\u20135)", "—")
        mood   = log.get("Mood Snapshot", "—")
        intent = log.get("Main Intent", "")

        energy_bar = "█" * int(energy) + "░" * (5 - int(energy)) if isinstance(energy, (int, float)) else str(energy)
        line = Text()
        line.append(f"  {name}", style="bold")
        line.append(f"  {dt}", style="dim")
        line.append(f"  energy ", style="dim")
        line.append(energy_bar, style="green" if int(energy or 0) >= 4 else "yellow" if int(energy or 0) >= 2 else "red")
        line.append(f"  mood: ", style="dim")
        line.append(mood, style=_MOOD_STYLE.get(mood, ""))
        console.print(line)
        if intent:
            console.print(f"    [dim]{intent}[/]")
        console.print()


def print_log_inline(log: dict) -> None:
    """Single log entry (used in --status)."""
    name   = log.get("Name", "—")
    dt     = log.get("Day Type", "—")
    energy = log.get("Energy (1\u20135)", "—")
    mood   = log.get("Mood Snapshot", "—")
    intent = log.get("Main Intent", "")
    energy_bar = "█" * int(energy) + "░" * (5 - int(energy)) if isinstance(energy, (int, float)) else str(energy)

    line = Text()
    line.append(f"  {name}", style="bold")
    line.append(f"  {dt}", style="dim")
    line.append("  energy ", style="dim")
    line.append(energy_bar, style="green" if int(energy or 0) >= 4 else "yellow" if int(energy or 0) >= 2 else "red")
    line.append("  mood: ", style="dim")
    line.append(mood, style=_MOOD_STYLE.get(mood, ""))
    console.print(line)
    if intent:
        console.print(f"    [dim]{intent}[/]")


# ── Study session formatting ──────────────────────────────────────────────────

def print_sessions(sessions: list[dict], title: str = "") -> None:
    if not sessions:
        warn("No study sessions found.")
        return

    label = title or f"Last {len(sessions)} study sessions"
    rule(label)

    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("title",  style="bold", max_width=36)
    tbl.add_column("type",   style="cyan",  no_wrap=True)
    tbl.add_column("depth",  no_wrap=True)
    tbl.add_column("dur",    style="dim",   no_wrap=True)
    tbl.add_column("date",   style="dim",   no_wrap=True)

    for s in sessions:
        depth = s.get("Depth Level", "—")
        depth_style = {"Deep": "bold green", "Medium": "yellow", "Light": "dim"}.get(depth, "")
        tbl.add_row(
            s.get("Session Title", "(untitled)"),
            s.get("Session Type", "—"),
            Text(depth, style=depth_style),
            f"{s.get('Duration', '—')}min",
            s.get("Date", "—"),
        )

    console.print(tbl)


# ── Issue formatting ──────────────────────────────────────────────────────────

def print_issues(issues: list[dict], title: str = "") -> None:
    if not issues:
        info("No open issues.")
        return

    label = title or f"{len(issues)} open issue(s)"
    rule(label)

    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("title",  style="bold", max_width=42)
    tbl.add_column("sev",    no_wrap=True)
    tbl.add_column("type",   style="dim",  no_wrap=True)
    tbl.add_column("status", no_wrap=True)

    _SEV_STYLE = {
        "S1 (Critical)": "bold red",
        "S2 (High)":     "dark_orange",
        "S3 (Medium)":   "yellow",
        "S4 (Low)":      "dim",
    }

    for i in issues:
        sev = i.get("Severity", "—")
        tbl.add_row(
            i.get("Issue", "(untitled)"),
            _styled(sev, _SEV_STYLE),
            i.get("Type", "—"),
            i.get("Status", "—"),
        )

    console.print(tbl)


# ── Engagements formatting ────────────────────────────────────────────────────

def print_engagements(engagements: list[dict], title: str = "") -> None:
    if not engagements:
        info("No active engagements.")
        return

    label = title or f"{len(engagements)} active engagement(s)"
    rule(label)

    for e in engagements:
        name   = e.get("Engagement Name", "(untitled)")
        etype  = e.get("Engagement Type", "—")
        domain = e.get("Domain", "—")
        rate   = e.get("Rate", "—")
        hrs    = e.get("Hours per Week", "—")
        line = Text()
        line.append(f"  {name}", style="bold")
        line.append(f"  {etype} · {domain}", style="dim")
        if rate and rate != "—":
            line.append(f"  ${rate}/hr", style="cyan")
        if hrs and hrs != "—":
            line.append(f"  {hrs}h/wk", style="dim")
        console.print(line)
    console.print()


# ── Gym session formatting ───────────────────────────────────────────────────

def print_gym_sessions(sessions: list[dict], title: str = "") -> None:
    if not sessions:
        warn("No gym sessions found.")
        return

    label = title or f"{len(sessions)} gym session(s)"
    rule(label)

    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("name",     style="bold", max_width=30)
    tbl.add_column("type",     style="cyan",  no_wrap=True)
    tbl.add_column("dur",      style="dim",   no_wrap=True)
    tbl.add_column("date",     style="dim",   no_wrap=True)

    for s in sessions:
        tbl.add_row(
            s.get("Session Name", "(untitled)"),
            s.get("Workout Type", "—"),
            f"{s.get('Duration', '—')}min",
            s.get("Date", "—"),
        )

    console.print(tbl)


def print_gym_exercises(exercises: list[dict], title: str = "") -> None:
    if not exercises:
        warn("No exercises found.")
        return

    label = title or f"{len(exercises)} exercise(s)"
    rule(label)

    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("name",    style="bold", max_width=30)
    tbl.add_column("muscle",  style="cyan",  no_wrap=True)
    tbl.add_column("equip",   style="dim",   no_wrap=True)
    tbl.add_column("sets/reps", style="dim", no_wrap=True)
    tbl.add_column("weight",  style="dim",   no_wrap=True)

    for e in exercises:
        sets = e.get("Sets", "—")
        reps = e.get("Reps", "—")
        weight = e.get("Last Weight", "—")
        tbl.add_row(
            e.get("Exercise", "(untitled)"),
            e.get("Muscle", "—"),
            e.get("Equipment", "—"),
            f"{sets}x{reps}",
            f"{weight}kg" if weight and weight != "—" else "—",
        )

    console.print(tbl)


# ── Swimming formatting ──────────────────────────────────────────────────────

def print_swimming(sessions: list[dict], title: str = "") -> None:
    if not sessions:
        warn("No swimming sessions found.")
        return

    label = title or f"{len(sessions)} swimming session(s)"
    rule(label)

    for s in sessions:
        line = Text()
        line.append(f"  {s.get('Session Name', '(untitled)')}", style="bold")
        stroke = s.get("Stroke Type", "—")
        laps = s.get("Laps", "—")
        dur = s.get("Duration", "—")
        line.append(f"  {stroke}", style="cyan")
        if laps and laps != "—":
            line.append(f"  {laps} laps", style="dim")
        if dur and dur != "—":
            line.append(f"  {dur}min", style="dim")
        line.append(f"  {s.get('Date', '—')}", style="dim")
        console.print(line)
    console.print()


# ── Identity log formatting ──────────────────────────────────────────────────

def print_identity_log(entries: list[dict], title: str = "") -> None:
    if not entries:
        warn("No identity log entries found.")
        return

    label = title or f"{len(entries)} identity log entries"
    rule(label)

    for e in entries:
        line = Text()
        line.append(f"  {e.get('Entry Name', '(untitled)')}", style="bold")
        state = e.get("Current State", "—")
        style = {"Active": "bold green", "Dormant": "dim", "Conflicted": "yellow"}.get(state, "")
        line.append(f"  {state}", style=style)
        line.append(f"  {e.get('Date', '—')}", style="dim")
        console.print(line)
        notes = e.get("Reflection", "")
        if notes:
            console.print(f"    [dim]{notes[:100]}[/]")
    console.print()


# ── Archetype formatting ─────────────────────────────────────────────────────

def print_archetypes(archetypes: list[dict], title: str = "") -> None:
    if not archetypes:
        warn("No archetypes found.")
        return

    label = title or f"{len(archetypes)} archetype(s)"
    rule(label)

    for a in archetypes:
        line = Text()
        line.append(f"  {a.get('Archetype', '(untitled)')}", style="bold")
        strength = a.get("Strength", "—")
        line.append(f"  strength: {strength}", style="cyan")
        line.append(f"  {a.get('Status', '—')}", style="dim")
        console.print(line)
    console.print()


# ── Meal formatting ──────────────────────────────────────────────────────────

def print_meals(meals: list[dict], title: str = "") -> None:
    if not meals:
        warn("No meals found.")
        return

    label = title or f"{len(meals)} meal(s)"
    rule(label)

    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("meal",   style="bold", max_width=30)
    tbl.add_column("type",   style="cyan",  no_wrap=True)
    tbl.add_column("cal",    style="dim",   no_wrap=True)
    tbl.add_column("date",   style="dim",   no_wrap=True)

    for m in meals:
        cal = m.get("Calories", "—")
        tbl.add_row(
            m.get("Meal", "(untitled)"),
            m.get("Meal Type", "—"),
            f"{cal} cal" if cal and cal != "—" else "—",
            m.get("Date", "—"),
        )

    console.print(tbl)


# ── Topic formatting ─────────────────────────────────────────────────────────

def print_topics(topics: list[dict], title: str = "") -> None:
    if not topics:
        warn("No topics found.")
        return

    label = title or f"{len(topics)} topic(s)"
    rule(label)

    _MASTERY_STYLE = {
        "Beginner": "dim",
        "Intermediate": "yellow",
        "Advanced": "cyan",
        "Expert": "bold green",
    }

    for t in topics:
        line = Text()
        line.append(f"  {t.get('Topic', '(untitled)')}", style="bold")
        mastery = t.get("Mastery Level", "—")
        line.append(f"  {mastery}", style=_MASTERY_STYLE.get(mastery, ""))
        area = t.get("Area", "—")
        line.append(f"  {area}", style="dim")
        console.print(line)
    console.print()


# ── Problem practice formatting ──────────────────────────────────────────────

def print_problems(problems: list[dict], title: str = "") -> None:
    if not problems:
        warn("No problems found.")
        return

    label = title or f"{len(problems)} problem(s)"
    rule(label)

    _DIFF_STYLE = {
        "Easy": "bold green",
        "Medium": "yellow",
        "Hard": "bold red",
    }

    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("name",   style="bold", max_width=36)
    tbl.add_column("diff",   no_wrap=True)
    tbl.add_column("source", style="dim",  no_wrap=True)
    tbl.add_column("solved", no_wrap=True)
    tbl.add_column("time",   style="dim",  no_wrap=True)

    for p in problems:
        diff = p.get("Difficulty", "—")
        solved = p.get("Solved?", "—")
        solved_style = "bold green" if solved in ("Yes", "Solved") else "yellow" if solved == "Partial" else "dim"
        tbl.add_row(
            p.get("Problem Name", "(untitled)"),
            _styled(diff, _DIFF_STYLE),
            p.get("Source", "—"),
            Text(solved, style=solved_style),
            f"{p.get('Time Taken', '—')}min",
        )

    console.print(tbl)


# ── Interactive field-filling for create/log actions ─────────────────────────

def interactive_fill(
    action_label: str,
    schema: dict[str, str],
    db_key: str,
    title_field: str,
    prefilled: dict,
    auto_date: bool,
    select_options: dict,
    relation_fields: dict | None,
) -> tuple[dict, dict] | None:
    """Walk the user through every field for a create/log action.

    Returns (fields_dict, relations_dict) or None if the user aborts.
    """
    from notion_ops import fetch_relation_options   # lazy import to avoid circular
    from datetime import date as _date

    console.print(f"\n[bold yellow]⚡ {action_label}[/] — fill fields "
                  "[dim](Enter=keep/skip, -=clear, q=abort)[/]\n")

    fields: dict = {}

    # ── Scalar fields ────────────────────────────────────────────────────────
    for field_name, field_type in schema.items():
        current = prefilled.get(field_name, "")

        # Auto-fill date if applicable
        if auto_date and field_type == "date" and field_name == "Date" and not current:
            current = _date.today().isoformat()

        # Show field prompt
        type_hint = field_type
        required = " [bold red]*[/]" if field_name == title_field else ""
        if current:
            prompt_str = f"  [cyan]{field_name}[/]{required} [dim]({type_hint}):[/] [bold][{current}][/] ▸ "
        else:
            prompt_str = f"  [cyan]{field_name}[/]{required} [dim]({type_hint}):[/] [dim](empty)[/] ▸ "

        # Show options for select/status/multi_select
        opts = select_options.get((db_key, field_name), [])
        if opts and field_type in ("select", "status", "multi_select"):
            opt_line = "    " + "  ".join(
                f"[dim]{i}.[/]{o}" for i, o in enumerate(opts, 1)
            )
            console.print(opt_line)

        try:
            raw = console.input(prompt_str).strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Aborted.[/]")
            return None

        if raw.lower() == "q":
            console.print("[dim]Aborted.[/]")
            return None

        if raw == "-":
            # Explicitly clear
            continue
        elif raw == "":
            # Keep current value
            if current:
                fields[field_name] = current
        else:
            # Parse input based on type
            if field_type in ("select", "status") and opts:
                # Accept number or exact text
                try:
                    idx = int(raw)
                    if 1 <= idx <= len(opts):
                        fields[field_name] = opts[idx - 1]
                    else:
                        fields[field_name] = raw
                except ValueError:
                    fields[field_name] = raw
            elif field_type == "multi_select" and opts:
                # Comma-separated numbers or text
                parts = [p.strip() for p in raw.split(",")]
                values = []
                for part in parts:
                    try:
                        idx = int(part)
                        if 1 <= idx <= len(opts):
                            values.append(opts[idx - 1])
                        else:
                            values.append(part)
                    except ValueError:
                        values.append(part)
                fields[field_name] = values
            elif field_type == "checkbox":
                fields[field_name] = raw.lower() in ("y", "yes", "true", "1")
            elif field_type == "number":
                try:
                    fields[field_name] = float(raw) if "." in raw else int(raw)
                except ValueError:
                    warn(f"  Invalid number '{raw}', skipping.")
            elif field_type == "date":
                if raw.lower() == "today":
                    fields[field_name] = _date.today().isoformat()
                else:
                    fields[field_name] = raw
            else:
                fields[field_name] = raw

    # ── Relation fields ──────────────────────────────────────────────────────
    relations: dict = {}
    if relation_fields:
        from notion_ops import search_relation_options
        console.print("\n  [bold dim]── Relations ──[/]")
        result = _pick_relations(relation_fields, fetch_relation_options, search_relation_options)
        if result is None:
            return None
        relations = result

    # ── Title required check ─────────────────────────────────────────────────
    if title_field not in fields:
        console.print(f"\n  [bold red]{title_field} is required.[/]")
        try:
            val = console.input(f"  [cyan]{title_field}[/] ▸ ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Aborted.[/]")
            return None
        if not val or val.lower() == "q":
            console.print("[dim]Aborted.[/]")
            return None
        fields[title_field] = val

    # ── Confirmation ─────────────────────────────────────────────────────────
    console.print(f"\n[bold yellow]⚡ {action_label} — summary[/]")
    for k, v in fields.items():
        val = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
        console.print(f"  [dim]{k}:[/]  {val}")
    for k, ids in relations.items():
        console.print(f"  [dim]{k}:[/]  {len(ids)} linked")
    console.print()

    try:
        answer = console.input("[bold]Confirm?[/] [dim](y/n)[/] → ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        console.print()
        return None

    if answer not in ("y", "yes", ""):
        console.print("[dim]Aborted.[/]")
        return None

    return fields, relations


def _pick_relations(relation_fields: dict[str, str],
                    fetch_fn, search_fn) -> dict | None:
    """Shared relation-picking logic used by both interactive_fill and interactive_relation_pick.
    Returns {field_name: [page_ids]} or None if aborted."""
    relations: dict = {}
    for rel_name, target_db in relation_fields.items():
        console.print(f"\n  [cyan]{rel_name}[/] [dim](→ {target_db})[/]")
        try:
            options = fetch_fn(target_db, limit=30)
        except Exception as e:
            options = []
            warn(f"  Could not load entries: {e}")

        if options:
            for i, opt in enumerate(options, 1):
                console.print(f"    [dim]{i}.[/] {opt['name']}")
            console.print("    [dim](numbers to pick, text to search, Enter=skip, q=abort)[/]")
        else:
            console.print("    [dim](no entries found — type to search, Enter=skip, q=abort)[/]")

        try:
            raw = console.input(f"  ▸ ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Aborted.[/]")
            return None

        if raw.lower() == "q":
            console.print("[dim]Aborted.[/]")
            return None
        if raw == "" or raw == "-":
            continue

        selected_ids = []
        parts = [p.strip() for p in raw.split(",")]
        for part in parts:
            try:
                idx = int(part)
                if 1 <= idx <= len(options):
                    selected_ids.append(options[idx - 1]["_id"])
                    console.print(f"    [dim]→[/] {options[idx - 1]['name']}")
                else:
                    warn(f"  Index {idx} out of range, skipping.")
            except ValueError:
                # Search by name via Notion API
                try:
                    search_results = search_fn(target_db, part, limit=10)
                except Exception:
                    search_results = []
                if not search_results:
                    # Fallback: local substring match
                    search_results = [o for o in options if part.lower() in o["name"].lower()]
                if len(search_results) == 1:
                    selected_ids.append(search_results[0]["_id"])
                    console.print(f"    [dim]→ matched:[/] {search_results[0]['name']}")
                elif len(search_results) > 1:
                    console.print(f"    [yellow]Matches for '{part}':[/]")
                    for i, m in enumerate(search_results, 1):
                        console.print(f"      [dim]{i}.[/] {m['name']}")
                    try:
                        pick = console.input("    pick # ▸ ").strip()
                        pidx = int(pick)
                        if 1 <= pidx <= len(search_results):
                            selected_ids.append(search_results[pidx - 1]["_id"])
                    except (ValueError, EOFError, KeyboardInterrupt):
                        pass
                else:
                    warn(f"  No match for '{part}', skipping.")

        if selected_ids:
            relations[rel_name] = selected_ids

    return relations


def interactive_relation_pick(
    action_label: str,
    relation_fields: dict[str, str],
) -> dict | None:
    """Interactive picker for relation fields on update actions.
    Returns {field_name: [page_ids]} or None if aborted.
    """
    from notion_ops import fetch_relation_options, search_relation_options

    console.print(f"\n[bold yellow]⚡ {action_label}[/] — link relations "
                  "[dim](Enter=skip, q=abort)[/]")
    console.print("  [bold dim]── Relations ──[/]")

    relations = _pick_relations(relation_fields, fetch_relation_options, search_relation_options)
    if relations is None:
        return None

    if not relations:
        console.print("\n  [dim]No relations selected.[/]")
        return {}

    # Summary + confirm
    console.print(f"\n[bold yellow]⚡ {action_label} — relation summary[/]")
    for k, ids in relations.items():
        console.print(f"  [dim]{k}:[/]  {len(ids)} linked")
    console.print()

    try:
        answer = console.input("[bold]Confirm?[/] [dim](y/n)[/] → ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        console.print()
        return None

    if answer not in ("y", "yes", ""):
        console.print("[dim]Aborted.[/]")
        return None

    return relations
