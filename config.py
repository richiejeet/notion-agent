"""
Central config — all database IDs, Ollama settings, cache settings.
"""
import os
from dotenv import load_dotenv

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN", "")

# ── All LifeHQ database IDs (Notion page ID = database ID for API calls) ──────
DATABASES = {
    "projects":       "your-database-id-here",  # Projects (Master)
    "daily_log":      "your-database-id-here",  # Daily Log
    "tasks":          "your-database-id-here",  # Tasks
    "study_sessions": "your-database-id-here",  # Study Sessions
    "issues":         "your-database-id-here",  # Issues
    "ideas":          "your-database-id-here",  # Ideas Inbox
    "engagements":    "your-database-id-here",  # Engagements
    "topics":         "your-database-id-here",  # Topics
    "gym_sessions":   "your-database-id-here",  # Gym Sessions
    "gym_exercises":  "your-database-id-here",  # Gym Exercises
    "swimming":       "your-database-id-here",  # Swimming Sessions
    "identity_log":   "your-database-id-here",  # Identity Log
    "archetypes":     "your-database-id-here",  # Archetype Tracker
    "food_planner":   "your-database-id-here",  # Food Planner
    "investments":         "your-database-id-here",  # Monthly Investments
    "problem_practice":    "your-database-id-here",  # Problem Practice
    "deliverables":        "your-database-id-here",  # Deliverables / Milestones
    "training_programs":   "your-database-id-here",  # Training Programs
    "tech_modules":        "your-database-id-here",  # Tech Modules
    "positioning_assets":  "your-database-id-here",  # Positioning Assets
}

# ── Ollama ─────────────────────────────────────────────────────────────────────
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# ── Cache ──────────────────────────────────────────────────────────────────────
CACHE_DIR = ".cache"
CACHE_TTL = int(os.getenv("CACHE_TTL", "3600"))   # workspace refresh interval (seconds)
MEMORY_MAX = int(os.getenv("MEMORY_MAX", "40"))    # max commands to keep in history
PROMPT_EXAMPLES = int(os.getenv("PROMPT_EXAMPLES", "10"))  # examples injected per call
