# notion-agent

Natural language Notion workspace manager. Type commands in terminal, agent executes them against your Notion databases via a local LLM (Ollama) — no cloud calls.

## Setup

### 1. Install Ollama

```bash
brew install ollama
```

Start the Ollama server (keep this running in a separate terminal, or set it up as a service):
```bash
ollama serve
```

Pull a model (pick one):
```bash
ollama pull qwen2.5:14b    # smarter, ~9GB, recommended if you have 16GB+ RAM
ollama pull llama3.2:3b    # fast and light, ~2GB
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Add your Notion API key

1. Go to https://www.notion.so/my-integrations
2. Click **+ New integration**, give it a name (e.g. "notion-agent"), select your workspace
3. Copy the **Internal Integration Token** (starts with `secret_`)
4. Open `.env` and replace `your_notion_integration_token_here` with it:

```
NOTION_TOKEN=secret_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OLLAMA_MODEL=qwen2.5:14b
```

5. In Notion, open each database you want to manage → click `...` → **Connections** → add your integration.

### 4. Add your database IDs and context

```bash
cp databases.example.json databases.json
cp context.example.md context.md
```

Fill `databases.json` with the ID from each database's Notion URL, and `context.md` with anything the agent should know about you. Both files are gitignored.

### 5. Test it

```bash
python agent.py "show all P0 projects"
```

---

## Usage

```bash
python agent.py "<natural language command>"
```

### Example commands

```bash
# Projects
python agent.py "show all P0 projects"
python agent.py "show building projects"
python agent.py "update regression pipeline status to Building"
python agent.py "set notion agent priority to P0"
python agent.py "mark financial_ml_lab as shipped"

# Daily Log
python agent.py "add daily log: built data.py, pushed to GitHub"
python agent.py "add daily log entry: deep work session on regression pipeline, energy was high"
python agent.py "show recent logs"
```

---

## File structure

```
agent.py          CLI entry point — parses args, dispatches actions, prints results
notion_client.py  All Notion API calls (list, find, update, create)
llm.py            Ollama integration — converts natural language → JSON action
config.py         Loads database IDs, model settings, env
.env              Secrets (gitignored — edit this file with your token)
databases.json    Your Notion database IDs (gitignored — see databases.example.json)
context.md        Personal context sent to the LLM (gitignored — see context.example.md)
requirements.txt  Python dependencies
```

---

## Databases connected

Database IDs live in `databases.json` (gitignored). To set up:

```bash
cp databases.example.json databases.json
```

Then replace each placeholder with the ID from the database's Notion URL, and share each database with your integration.

### Projects fields you can set
`Status`, `Priority`, `Domain`, `Tier`, `Notes`, `One-liner`, `Repo/Link`, `Last Updated`, `Ethics flags`

> Note: `Deadline` is a rollup (auto-computed from Milestones) and cannot be set directly.

### Daily Log fields you can set
`Name`, `Date`, `Day Type`, `Energy (1–5)`, `Sleep Hours`, `Areas Touched`, `Main Intent`, `Mood Snapshot`, `Big 3 Done?`

---

## Changing the model

Edit `.env`:
```
OLLAMA_MODEL=llama3.2:3b
```

Or set it inline:
```bash
OLLAMA_MODEL=llama3.2:3b python agent.py "show P0 projects"
```
