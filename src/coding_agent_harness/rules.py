import os
import yaml
from pathlib import Path

def project_root():
    """Walk up from this file until we find a .sidekick directory."""
    for parent in Path(__file__).resolve().parents:
        if (parent / ".sidekick").is_dir():
            return parent
    return Path.cwd()

ROOT_DIR = project_root()

RULES_DIR = ROOT_DIR / ".sidekick" / "rules"

def parse_frontmatter(text: str) -> dict | None:
    """Return the YAML frontmatter as a dict, or None if absent/invalid."""
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    try:
        meta = yaml.safe_load(parts[1])
    except yaml.YAMLError:
        return None
    return meta if isinstance(meta, dict) else None

def find_rules() -> dict:
    rules = {}
    for path in RULES_DIR.glob("*.md"):
        meta = parse_frontmatter(path.read_text(encoding = "utf-8"))
        if not meta:
            continue
        name = meta["name"]
        description = " ".join(str(meta["description"]).split())
        alwaysApply = meta["alwaysApply"]
        rules.setdefault(name, 
        {"description": description, "path": path, "content": path.read_text(encoding = "utf-8"), "alwaysApply": alwaysApply})
        
    return rules

RULES = find_rules()

def always_rules_prompt():
    return "\n".join(f"{r["content"]}" for name, r in RULES.items() if r["alwaysApply"] == True)

def notalways_rules_prompt():
    return "\n".join(f"{name}: {r["description"]}" for name, r in RULES.items() if r["alwaysApply"] == False)

def read_rule(name):
    if name not in RULES:
        return f"No rule named: {name}"

    content = RULES[name]["content"]
    return f"{name} skill has the following content: {content}"
