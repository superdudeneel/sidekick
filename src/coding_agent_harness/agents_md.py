from pathlib import Path
import yaml

from coding_agent_harness.home import project_root

ROOT_DIR = project_root()

AGENTS_MD_DIR = ROOT_DIR

def status():
    path = AGENTS_MD_DIR / "AGENTS.md"
    if not path.is_file():
        return "not found"
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return "empty"
    return "loaded"


def load_rules():
    rules = []
    for path in AGENTS_MD_DIR.glob("AGENTS.md"):
        content = path.read_text(encoding = "utf-8")
        rules.append(content)

    if len(rules) == 0:
        return ""
    return f"These are the persistent instructions regarding the current project dir you are working in: {rules[0]}"


    