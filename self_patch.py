"""
Self-patching module — lets notion-agent write code to extend itself.

Supported operation: add_db_handler
  1. Fetches the live Notion database schema (field names + types)
  2. Generates Python code using templates (deterministic — no LLM hallucination)
     - SCHEMA dict constant in notion_ops.py
     - log_X() and list_X() handler functions in notion_ops.py
     - Schema documentation block in llm.py
     - Action lines in llm.py
     - Dispatch elif cases in agent.py
  3. Shows colour-coded diffs for all 3 files
  4. Asks for approval
  5. Creates a git checkpoint before touching anything
  6. Applies patches with syntax validation; auto-reverts on failure

Usage (via agent.py dispatch):
  python agent.py "add gym session support"
  python agent.py "enable food planner logging"
  python agent.py "wire up the swimming database"
"""
import difflib
import re
import subprocess
import sys
from datetime import date as _date
from pathlib import Path

import ui
from config import NOTION_TOKEN, DATABASES

ROOT       = Path(__file__).parent
NOTION_OPS = ROOT / "notion_ops.py"
LLM_PY     = ROOT / "llm.py"
AGENT_PY   = ROOT / "agent.py"

# Databases that already have full handlers — warn if user tries to re-add
_ALREADY_HANDLED = {
    "projects", "daily_log", "tasks", "study_sessions",
    "issues", "ideas", "engagements",
    "gym_sessions", "gym_exercises", "swimming",
    "identity_log", "archetypes", "food_planner",
    "topics", "problem_practice",
}


# ── Git ────────────────────────────────────────────────────────────────────────

def git_checkpoint(message: str) -> None:
    """
    Commit current working state before applying any patch.
    Silently skips if git is not installed or there is no repository.
    """
    # Skip entirely if no .git folder exists
    if not (ROOT / ".git").exists():
        ui.info("  git: no repository found — skipping checkpoint")
        return
    try:
        subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True, capture_output=True)
        r = subprocess.run(
            ["git", "commit", "-m", f"[auto-checkpoint] {message}"],
            cwd=ROOT, capture_output=True, text=True,
        )
        if "nothing to commit" in (r.stdout + r.stderr):
            ui.info("  git: working tree clean — no checkpoint needed")
        else:
            first = (r.stdout or "").strip().split("\n")[0]
            ui.info(f"  git checkpoint: {first}")
    except FileNotFoundError:
        ui.info("  git: not installed — skipping checkpoint")
    except Exception as e:
        ui.warn(f"  git checkpoint failed: {e}")


# ── Syntax validation ──────────────────────────────────────────────────────────

def _validate_syntax(path: Path) -> tuple[bool, str]:
    r = subprocess.run(
        [sys.executable, "-m", "py_compile", str(path)],
        capture_output=True, text=True,
    )
    return r.returncode == 0, r.stderr.strip()


# ── Diff display ───────────────────────────────────────────────────────────────

def _show_diff(old: str, new: str, label: str) -> None:
    diff = list(difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"{label} (before)",
        tofile=f"{label} (after)",
        n=3,
    ))
    if not diff:
        ui.console.print("  [dim](no changes)[/]")
        return
    for line in diff:
        line = line.rstrip("\n")
        if   line.startswith(("+++", "---")): ui.console.print(f"[dim]{line}[/]")
        elif line.startswith("+"):            ui.console.print(f"[green]{line}[/]")
        elif line.startswith("-"):            ui.console.print(f"[red]{line}[/]")
        elif line.startswith("@@"):           ui.console.print(f"[cyan]{line}[/]")
        else:                                 ui.console.print(f"[dim]{line}[/]")


# ── Notion schema fetcher ──────────────────────────────────────────────────────

def _fetch_notion_schema(db_key: str) -> dict[str, str]:
    """
    Call GET /databases/{id} and return {field_name: field_type}.
    Field types: title, rich_text, select, multi_select, number, date,
                 checkbox, url, status, relation, rollup, formula, etc.
    """
    import requests
    db_id = DATABASES[db_key]
    headers = {
        "Authorization":  f"Bearer {NOTION_TOKEN}",
        "Notion-Version": "2022-06-28",
    }
    r = requests.get(
        f"https://api.notion.com/v1/databases/{db_id}",
        headers=headers, timeout=20,
    )
    r.raise_for_status()
    props = r.json().get("properties", {})
    return {name: prop["type"] for name, prop in props.items()}


# ── Template-based code generators ────────────────────────────────────────────

def _gen_schema_dict(db_key: str, schema: dict[str, str]) -> str:
    """
    Generate the SCHEMA dict constant for notion_ops.py.
    Marks read-only types so _build_props skips them gracefully.
    """
    const = db_key.upper() + "_SCHEMA"
    writable_types = {
        "title", "rich_text", "select", "multi_select",
        "number", "date", "checkbox", "url", "status",
    }
    lines = [f"{const}: dict[str, str] = {{"]
    for name, typ in schema.items():
        if typ in writable_types:
            lines.append(f"    {name!r}: {typ!r},")
        else:
            lines.append(f"    # {name!r}: {typ!r},  ← read-only, excluded")
    lines.append("}")
    return "\n".join(lines)


def _gen_handler_functions(db_key: str, schema: dict[str, str]) -> str:
    """
    Generate log_X() and list_X() using the exact same helpers as existing handlers:
    _build_props, _fmt, _post, _query_db, _flatten.
    """
    const       = db_key.upper() + "_SCHEMA"
    title_field = next((n for n, t in schema.items() if t == "title"), "Name")
    has_date    = "Date" in schema

    # ── log_X ─────────────────────────────────────────────────────────────────
    log_lines = [
        f"def log_{db_key}(fields: dict) -> dict:",
        f"    props, skipped = _build_props({const}, fields)",
        f"    if {title_field!r} not in props:",
        f"        return {{\"error\": \"{title_field} is required.\"}}",
    ]
    if has_date:
        log_lines += [
            "    if \"Date\" not in props:",
            "        props[\"Date\"] = _fmt(\"date\", _date.today().isoformat())",
        ]
    log_lines += [
        f"    result = _post(\"/pages\", {{",
        f"        \"parent\":     {{\"database_id\": DATABASES[{db_key!r}]}},",
        f"        \"properties\": props,",
        f"    }})",
        f"    return {{\"created\": result[\"id\"], \"url\": result[\"url\"], \"skipped\": skipped}}",
    ]
    log_fn = "\n".join(log_lines)

    # ── list_X ────────────────────────────────────────────────────────────────
    # Pick the best sort field: Date if exists, else created_time
    if has_date:
        sort_block = (
            f"        \"sorts\": [{{\"property\": \"Date\", \"direction\": \"descending\"}}],"
        )
    else:
        sort_block = (
            f"        \"sorts\": [{{\"timestamp\": \"created_time\", \"direction\": \"descending\"}}],"
        )

    list_lines = [
        f"def list_{db_key}(limit: int = 10) -> list[dict]:",
        f"    results = _query_db(DATABASES[{db_key!r}], {{",
        f"        \"page_size\": limit,",
        sort_block,
        f"    }}, page_size=limit)",
        f"    return [_flatten(p) for p in results]",
    ]
    list_fn = "\n".join(list_lines)

    return log_fn + "\n\n\n" + list_fn


def _gen_llm_schema_section(db_key: str, schema: dict[str, str]) -> str:
    """
    Generate the human-readable schema block for injection into llm.py's _STATIC_SCHEMA.
    Follows the same format as existing schema entries (e.g. STUDY SESSIONS).
    """
    writable_types = {
        "title", "rich_text", "select", "multi_select",
        "number", "date", "checkbox", "url", "status",
    }
    title_field = next((n for n, t in schema.items() if t == "title"), "Name")
    heading     = f"X. {db_key.upper().replace('_', ' ')}"

    lines = [heading, "   Writable fields:"]
    for name, typ in schema.items():
        if typ in writable_types:
            lines.append(f"   {name:<30} {typ}")
        else:
            lines.append(f"   # {name:<28} {typ} (read-only — skip)")

    lines.append(
        f"   ⚠️  Title field is {title_field!r}. "
        "Use exact field names as shown above."
    )
    lines.append("")
    return "\n".join(lines)


def _gen_llm_action_lines(db_key: str) -> str:
    label = db_key.replace("_", " ")
    return (
        f"log_{db_key:<20} → log a new {label} entry. Use \"fields\": {{field: value}}\n"
        f"query_{db_key:<19} → list recent {label} entries"
    )


def _gen_dispatch_cases(db_key: str) -> str:
    """Generate the agent.py elif block. Fully templated — no LLM."""
    label = db_key.replace("_", " ")
    w1 = "─" * max(1, 68 - len(f"log_{db_key}"))
    w2 = "─" * max(1, 68 - len(f"query_{db_key}"))
    return (
        f"\n    # ── log_{db_key} {w1}\n"
        f"    elif act == \"log_{db_key}\":\n"
        f"        result = nc.log_{db_key}(action.get(\"fields\", {{}}))\n"
        f"        if \"error\" in result:\n"
        f"            ui.error(result[\"error\"])\n"
        f"        else:\n"
        f"            ui.success(\"{label.capitalize()} logged\", url=result[\"url\"])\n"
        f"\n"
        f"    # ── query_{db_key} {w2}\n"
        f"    elif act == \"query_{db_key}\":\n"
        f"        entries = nc.list_{db_key}()\n"
        f"        ui.print_generic_list(entries, title=\"Recent {label} entries\")\n"
    )


# ── Patch applicator ───────────────────────────────────────────────────────────

def _safe_apply(path: Path, new_content: str) -> bool:
    """
    Write new_content to path, validate Python syntax, revert on failure.
    Returns True only if the patch was applied and syntax is clean.
    """
    old = path.read_text()
    path.write_text(new_content)
    ok, err = _validate_syntax(path)
    if not ok:
        path.write_text(old)
        ui.error(f"Syntax error in {path.name} — reverted:\n  {err}")
        return False
    ui.console.print(f"  [green]✓[/] {path.name}")
    return True


# ── Main entry ─────────────────────────────────────────────────────────────────

def handle(action: dict) -> None:
    op     = action.get("operation", "").strip()
    db_key = action.get("db_key", "").strip()

    if op == "add_db_handler":
        _add_db_handler(db_key)
    else:
        ui.error(
            f"Unknown patch operation: {op!r}\n"
            "Currently supported: add_db_handler\n"
            "Example: python agent.py \"add gym session support\""
        )


def _add_db_handler(db_key: str) -> None:
    # ── Guards ────────────────────────────────────────────────────────────────
    if not db_key:
        ui.error("patch_self requires a db_key. Example: 'gym_sessions'")
        return

    if db_key not in DATABASES:
        available = [k for k in DATABASES if k not in _ALREADY_HANDLED]
        ui.error(
            f"'{db_key}' not in config.py DATABASES.\n"
            f"Not-yet-handled databases: {available}"
        )
        return

    if db_key in _ALREADY_HANDLED:
        ui.warn(f"'{db_key}' already has a full handler. Nothing to add.")
        return

    existing_ops = NOTION_OPS.read_text()
    if f"def log_{db_key}" in existing_ops:
        ui.warn(f"log_{db_key}() already exists in notion_ops.py — nothing to do.")
        return

    ui.console.print(f"\n[bold cyan]⚙  Self-patch:[/]  add [bold]{db_key}[/] handler\n")

    # ── 1. Fetch live Notion schema ───────────────────────────────────────────
    with ui.spinner(f"Fetching {db_key} schema from Notion..."):
        try:
            schema = _fetch_notion_schema(db_key)
        except Exception as e:
            ui.error(f"Schema fetch failed: {e}")
            return

    field_summary = "  ".join(f"[bold]{n}[/] [dim]({t})[/]" for n, t in schema.items())
    ui.console.print(f"  [dim]Fields:[/]  {field_summary}\n")

    # ── 2. Generate all code (deterministic templates) ────────────────────────
    schema_dict   = _gen_schema_dict(db_key, schema)
    handlers      = _gen_handler_functions(db_key, schema)
    llm_section   = _gen_llm_schema_section(db_key, schema)
    llm_actions   = _gen_llm_action_lines(db_key)
    dispatch_code = _gen_dispatch_cases(db_key)

    # ── 3. Build new file contents ────────────────────────────────────────────
    sep = (
        f"\n\n\n# ── {db_key} "
        f"(auto-generated {_date.today().isoformat()}) "
        f"{'─' * max(1, 56 - len(db_key))}\n\n"
    )
    new_ops = existing_ops.rstrip() + sep + schema_dict + "\n\n\n" + handlers + "\n"

    existing_llm = LLM_PY.read_text()
    schema_marker = "=== SUPPORTED ACTIONS ==="
    if schema_marker in existing_llm:
        new_llm = existing_llm.replace(
            schema_marker,
            llm_section + "\n" + schema_marker,
        )
    else:
        new_llm = existing_llm
        ui.warn("Could not find schema marker in llm.py — schema section skipped.")

    # Insert action lines just before update_context
    action_marker = "update_context"
    if action_marker in new_llm:
        idx = new_llm.index(action_marker)
        new_llm = new_llm[:idx] + llm_actions + "\n" + new_llm[idx:]

    existing_agent = AGENT_PY.read_text()
    dispatch_marker = "    # ── unknown ─"
    if dispatch_marker in existing_agent:
        new_agent = existing_agent.replace(
            dispatch_marker,
            dispatch_code + dispatch_marker,
        )
    else:
        new_agent = existing_agent
        ui.warn("Could not find dispatch marker in agent.py — dispatch cases skipped.")

    # ── 4. Show diffs ──────────────────────────────────────────────────────────
    ui.rule("Proposed changes")

    ui.console.print(f"\n[bold]1 / 3  notion_ops.py[/]  "
                     f"[dim](new SCHEMA dict + log_{db_key}() + list_{db_key}())[/]")
    _show_diff(existing_ops, new_ops, "notion_ops.py")

    ui.console.print(f"\n[bold]2 / 3  llm.py[/]  [dim](schema docs + action lines)[/]")
    _show_diff(existing_llm, new_llm, "llm.py")

    ui.console.print(f"\n[bold]3 / 3  agent.py[/]  [dim](dispatch elif cases)[/]")
    _show_diff(existing_agent, new_agent, "agent.py")

    ui.console.print()

    # ── 5. Confirm ─────────────────────────────────────────────────────────────
    try:
        answer = ui.console.input(
            "[bold]Apply all 3 patches?[/] [dim](y/n)[/] → "
        ).strip().lower()
    except (EOFError, KeyboardInterrupt):
        ui.console.print()
        ui.info("Aborted.")
        return
    if answer not in ("y", "yes"):
        ui.info("Aborted — nothing changed.")
        return

    # ── 6. Git checkpoint ──────────────────────────────────────────────────────
    ui.console.print()
    git_checkpoint(f"before self-patch: add {db_key} handler")
    ui.console.print()

    # ── 7. Apply (each reverts itself on syntax failure) ──────────────────────
    ui.console.print("[dim]Applying patches...[/]")
    ops_ok = _safe_apply(NOTION_OPS, new_ops)

    llm_ok = False
    if ops_ok:
        llm_ok = _safe_apply(LLM_PY, new_llm)

    agent_ok = False
    if llm_ok:
        agent_ok = _safe_apply(AGENT_PY, new_agent)

    ui.console.print()
    if agent_ok:
        ui.success(
            f"Self-patch complete — {db_key} is now fully wired.",
        )
        ui.info(f'  Read:  python agent.py "show recent {db_key.replace("_", " ")}"')
        ui.info(f'  Write: python agent.py "log {db_key.replace("_", " ")}: ..."')
    else:
        ui.error(
            "One or more patches failed and were reverted.\n"
            "The git checkpoint before the patch is still intact."
        )
