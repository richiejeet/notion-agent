"""
Central config — database IDs (from databases.json), Ollama settings, cache settings.
"""
import json
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN", "")

# ── Database IDs (Notion page ID = database ID for API calls) ────────────────
# Loaded from databases.json (gitignored). Copy databases.example.json to start.
_DB_FILE = Path(os.getenv("NOTION_DATABASES_FILE", Path(__file__).parent / "databases.json"))


def _load_databases() -> dict[str, str]:
    if not _DB_FILE.exists():
        print(f"[config] {_DB_FILE} not found — copy databases.example.json and fill in your IDs.")
        return {}
    with open(_DB_FILE) as f:
        return json.load(f)


DATABASES = _load_databases()

# ── Ollama ─────────────────────────────────────────────────────────────────────
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# ── Cache ──────────────────────────────────────────────────────────────────────
CACHE_DIR = ".cache"
CACHE_TTL = int(os.getenv("CACHE_TTL", "3600"))   # workspace refresh interval (seconds)
MEMORY_MAX = int(os.getenv("MEMORY_MAX", "40"))    # max commands to keep in history
PROMPT_EXAMPLES = int(os.getenv("PROMPT_EXAMPLES", "10"))  # examples injected per call
