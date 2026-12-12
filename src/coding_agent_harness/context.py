import os
import subprocess
from datetime import datetime
from coding_agent_harness.todos import todos_prompt


SEEN = {}

def note_read(path):
    SEEN[path] = os.path.getmtime(path)

def stale_files():
    return [p for p, mtime in SEEN.items() if os.path.getmtime(p) != mtime]

def git_branch():
    result = subprocess.run(
        "git branch --show-current", shell = True, capture_output = True, text = True
    )
    return result.stdout.strip() or "(detached)"

def todos_note():
    plan = todos_prompt()
    return f"\n<todos>\n{plan}\n</todos>" if plan else ""

def reminder():
    """The block we append to the messages on every turn"""
    return {
        "role": "user",
        "content": (
            "<env>\n"
            f"time: {datetime.now():%Y-%m-%d %H:%M}\n"
            f"git branch: {git_branch()}\n"
            "</env>" + stale_note() + todos_note()
        ),
    }

def stale_note():
    """Warn about files that changed on disk since the agent read them"""
    changed = stale_files()
    if not changed:
        return ""
    return (
        "\n<system-reminder>"
        "These files changed on the disk since you last read them. Read them again "
        "before editing: \n" + "\n".join(changed) + "\n</system-reminder>"
    )