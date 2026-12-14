from pathlib import Path
import yaml

def project_root() -> Path:
    """Walk up from this file until we find a .sidekick directory."""
    for parent in Path(__file__).resolve().parents:
        if (parent / ".sidekick").is_dir():
            return parent
    return Path.cwd()

ROOT_DIR = project_root()

AGENTS_MD_DIR = ROOT_DIR

def load_rules():
    rules = []
    for path in AGENTS_MD_DIR.glob("AGENTS.md"):
        content = path.read_text(encoding = "utf-8")
        rules.append(content)

    return f"These are the persistent instructions regarding the project: {rules[0]}"


    