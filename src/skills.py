from pathlib import Path
import yaml

def project_root() -> Path:
    """Walk up from this file until we find a .sidekick directory."""
    for parent in Path(__file__).resolve().parents:
        if (parent / ".sidekick").is_dir():
            return parent
    return Path.cwd()

SKILLS_DIR = [
    project_root() / ".sidekick" / "skills",
    Path.home() / ".sidekick" / "skills",
]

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


def find_skills() -> dict:
    """Map each skill name to its description and SKILL.md path."""
    skills = {}
    for directory in SKILLS_DIR:
        for path in sorted(directory.glob("*/SKILL.md")):
            meta = parse_frontmatter(path.read_text(encoding="utf-8"))
            if not meta or "name" not in meta or "description" not in meta:
                continue  # or log a warning
            description = " ".join(str(meta["description"]).split())
            # setdefault: first directory wins, so project overrides user
            skills.setdefault(meta["name"], {"description": description, "path": path})
    return skills

SKILLS = find_skills()

def skills_prompt() -> str:
    return "\n".join(f"- {name}: {s['description']}" for name, s in SKILLS.items())

def read_skill(name: str) -> str:
    if name not in SKILLS:
        return f"No skill named '{name}'."
    path = SKILLS[name]["path"]
    return f"Skill directory: {path.parent}\n\n" + path.read_text(encoding="utf-8")