from pathlib import Path
import yaml

from coding_agent_harness.home import project_root


def skill_directories() -> list[Path]:
    """The only directories skill files may be read from."""
    return [
        project_root() / ".sidekick" / "skills",
        Path.home() / ".sidekick" / "skills",
    ]


# Import-time snapshot for existing imports. Discovery calls
# skill_directories() so a later SIDEKICK_WORKSPACE override is honored.
SKILLS_DIR = skill_directories()


def is_skill_path(path: Path) -> bool:
    """True when `path` resolves inside a configured skill directory.

    Symlinks that land outside those directories are rejected.
    """
    try:
        resolved = path.resolve()
    except OSError:
        return False
    for directory in skill_directories():
        if resolved.is_relative_to(directory.resolve()):
            return True
    return False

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
    for directory in skill_directories():
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*/SKILL.md")):
            if not is_skill_path(path):
                continue
            meta = parse_frontmatter(path.resolve().read_text(encoding="utf-8"))
            if not meta or "name" not in meta or "description" not in meta:
                continue  # or log a warning
            description = " ".join(str(meta["description"]).split())
            # setdefault: first directory wins, so project overrides user
            skills.setdefault(meta["name"], {"description": description, "path": path.resolve()})
    return skills

SKILLS = find_skills()

def skills_prompt() -> str:
    return "\n".join(f"- {name}: {s['description']}" for name, s in SKILLS.items())

def read_skill(name: str) -> str:
    if name not in SKILLS:
        return f"No skill named '{name}'."
    path = Path(SKILLS[name]["path"])
    try:
        resolved = path.resolve()
    except OSError:
        return f"Error: path is outside allowed skill directories: {path}"
    if not is_skill_path(resolved):
        return f"Error: path is outside allowed skill directories: {resolved}"
    return f"Skill directory: {resolved.parent}\n\n" + resolved.read_text(encoding="utf-8")