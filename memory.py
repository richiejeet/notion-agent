"""
Command memory — every successful command is saved and replayed as few-shot
examples in future prompts. This is how the agent gets smarter with use:
your personal command patterns teach it your shorthand and naming conventions.

Also provides find_replay(): before calling the LLM, check if an identical or
near-identical command was already executed successfully and offer to reuse it.
"""
import difflib
import json
import re
import time
from pathlib import Path

from config import CACHE_DIR, MEMORY_MAX, PROMPT_EXAMPLES

_MEMORY_FILE = Path(CACHE_DIR) / "memory.jsonl"


def save(command: str, action: dict, success: bool = True) -> None:
    """Append a command + its resolved action to persistent memory."""
    Path(CACHE_DIR).mkdir(exist_ok=True)
    entry = {
        "ts":      time.time(),
        "cmd":     command,
        "action":  action,
        "success": success,
    }
    with open(_MEMORY_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")

    # Trim to MEMORY_MAX lines (keep tail)
    try:
        lines = _MEMORY_FILE.read_text().splitlines()
        if len(lines) > MEMORY_MAX:
            _MEMORY_FILE.write_text("\n".join(lines[-MEMORY_MAX:]) + "\n")
    except Exception:
        pass


def load_recent(n: int = PROMPT_EXAMPLES) -> list[dict]:
    """Return the n most recent successful entries."""
    if not _MEMORY_FILE.exists():
        return []
    entries = []
    for line in _MEMORY_FILE.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
            if e.get("success"):
                entries.append(e)
        except json.JSONDecodeError:
            pass
    return list(reversed(entries))[:n]   # most recent first


def format_for_prompt(entries: list[dict]) -> str:
    """Format recent commands as few-shot examples for the LLM prompt."""
    if not entries:
        return ""
    lines = ["YOUR RECENT COMMAND PATTERNS (follow these):"]
    for e in reversed(entries):   # chronological order
        action_str = json.dumps(e["action"], separators=(",", ":"))
        lines.append(f'  "{e["cmd"]}" → {action_str}')
    return "\n".join(lines)


def _normalize(s: str) -> str:
    """
    Lowercase, strip punctuation, remove common filler words.
    Used for near-exact command matching.
    """
    s = s.strip().lower()
    s = re.sub(r"[^\w\s]", " ", s)
    stopwords = {"please", "can", "you", "the", "a", "an", "my", "i", "could", "would", "just"}
    return " ".join(w for w in s.split() if w not in stopwords)


def find_replay(command: str) -> "dict | None":
    """
    Check whether a recent successful command is an exact or near-exact match.

    Match tiers (checked in order, returns first hit):
      1. Exact match          — case-insensitive, stripped
      2. Normalized match     — punctuation + filler words removed
      3. High similarity      — SequenceMatcher ratio >= 0.92 on normalized forms

    Returns the full memory entry dict (keys: ts, cmd, action, success),
    or None if no match is found.
    """
    if not _MEMORY_FILE.exists():
        return None

    cmd_stripped = command.strip().lower()
    cmd_norm     = _normalize(command)

    for entry in load_recent(n=MEMORY_MAX):
        stored = entry.get("cmd", "")

        # Tier 1: exact (case-insensitive)
        if stored.strip().lower() == cmd_stripped:
            return entry

        # Tier 2: normalized
        if _normalize(stored) == cmd_norm:
            return entry

        # Tier 3: high sequence similarity
        ratio = difflib.SequenceMatcher(None, cmd_norm, _normalize(stored)).ratio()
        if ratio >= 0.92:
            return entry

    return None


def show_history(limit: int = 20) -> None:
    """Pretty-print recent command history to stdout."""
    entries = load_recent(limit)
    if not entries:
        print("No command history yet.")
        return
    print(f"Last {len(entries)} commands:\n")
    for e in reversed(entries):
        ts = time.strftime("%Y-%m-%d %H:%M", time.localtime(e["ts"]))
        icon = "✓" if e["success"] else "✗"
        print(f"  [{icon}] {ts}  {e['cmd']!r}")
