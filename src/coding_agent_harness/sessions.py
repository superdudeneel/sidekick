"""File to manage the sessions done by the agent in static files in ~/.sidekick / sessions folder"""

from pathlib import Path
from datetime import datetime
import json
import re

from coding_agent_harness.home import project_root

HOME_DIR = Path.home()
PROJECT_DIR = re.sub(r"[^A-Za-z0-9._-]", "-", str(project_root().resolve()))

SESSIONS_DIR = HOME_DIR / ".sidekick" / "sessions" / PROJECT_DIR
CURRENT = datetime.now().strftime("%Y%m%d-%H%M%S")
WRITTEN = 0

def path_for(session_id: str):
    return SESSIONS_DIR / f"{session_id}.jsonl"

def save(messages):
    global WRITTEN
    SESSIONS_DIR.mkdir(parents = True, exist_ok = True)
    with path_for(CURRENT).open("a") as f:
        for message in messages[WRITTEN:]:
            f.write(json.dumps(message) + "\n")
    WRITTEN = len(messages)

def compacted(messages):
    """Compaction rewrites history, so record the result and start from it."""
    global WRITTEN
    with path_for(CURRENT).open("a") as f:
        f.write(json.dumps({"compacted": messages}) + "\n")
    WRITTEN = len(messages)

def load(session_id):
    messages = []
    path = path_for(session_id)
    for line in path.read_text().splitlines():
        try:
            entry = json.loads(line)

        except json.JSONDecodeError:
            continue

        if "compacted" in entry:
            messages = list(entry["compacted"])
        else:
            messages.append(entry)

    return messages

def open_session(session_id):
    """Switch to a past chat and become it."""
    global CURRENT, WRITTEN
    CURRENT = session_id
    messages = load(session_id)
    WRITTEN = len(messages)
    return messages

def title(messages):
    for message in messages:
        if message["role"] == "user":
            return " ".join(str(message.get("content") or "").split())[:60]
    return "(empty)"

def all_sessions():
    """Newest first."""
    if not SESSIONS_DIR.exists():
        return []
    files = sorted(
        SESSIONS_DIR.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    return [{"id": p.stem, "title": title(load(p.stem))} for p in files]