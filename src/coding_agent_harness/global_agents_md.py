from pathlib import Path
import yaml

from coding_agent_harness.home import project_root

ROOT_DIR = project_root()
HOME_DIR = Path.home()

GLOBAL_INSTRUCTIONS = HOME_DIR / ".sidekick" / "AGENTS.md"

def load_global_instructions():
    path = GLOBAL_INSTRUCTIONS
    if not path.is_file():
        return ""
    content = path.read_text(encoding = "utf-8")
    return f"These are some persistent rules and instructions which apply to every single repository you are working in: {content}"
