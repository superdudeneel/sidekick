import yaml
from pathlib import Path, PurePosixPath

from coding_agent_harness.home import project_root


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


def body_of(text: str) -> str:
    """The instruction text, without the frontmatter."""
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2].strip()
    return text.strip()

def normalize_globs(raw) -> list[str]:  # splitting paths on comma's
    if not raw:
        return []
    if isinstance(raw, str):
        raw = raw.split(",")          # "a, b, c" -> ["a", " b", " c"]
    return [
        str(g).strip().replace("\\", "/")
        for g in raw
        if str(g).strip()
    ]

def find_rules() -> dict:
    rules = {}
    if not RULES_DIR.is_dir():
        return rules
    for path in RULES_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        meta = parse_frontmatter(text)
        if not meta:
            continue
        
        name = meta.get("name") or path.stem
        description = " ".join(str(meta.get("description") or "").split())
        rules.setdefault(name, {
            "description": description,
            "path": path,
            "body": body_of(text),
            "alwaysApply": bool(meta.get("alwaysApply")),
            "globs": normalize_globs(meta.get("globs")),
        })
    return rules


RULES = find_rules()

def always_rules_prompt():
    return "\n\n".join(
        r["body"] for r in RULES.values() if r["alwaysApply"] and r["body"]
    )

def rules_prompt():
    """The rules section of the system prompt. Path rules are not inlined here."""
    parts = []
    always = always_rules_prompt()
    if always:
        parts.append("Follow these rules on every task:\n\n" + always)
    if any(r["globs"] and not r["alwaysApply"] for r in RULES.values()):
        parts.append(
            "When you read or edit a file, rules for that path are added on the "
            "next turn inside <rules>. Follow them."
        )
    return "\n\n".join(parts)

def hits(path, pattern):
    """True when `path` is inside the project and matches a rule glob.

    Globs are project-relative (`src/**/*.py`). full_match is required:
    Path.match compares from the right and misses a `**` in the middle, so
    `src/**/*.py` would never attach.
    """
    try:
        rel = Path(path).resolve().relative_to(ROOT_DIR).as_posix()
    except ValueError:
        return False
    return PurePosixPath(rel.casefold()).full_match(pattern.casefold())


def catalog():
    """One line per rule for the startup banner. Always-on first, then globs."""
    always = [f"always · {name}" for name, rule in RULES.items() if rule["alwaysApply"]]
    globs = [
        f"{name} · {', '.join(rule['globs'])}"
        for name, rule in RULES.items()
        if rule["globs"] and not rule["alwaysApply"]
    ]
    return always + globs


def active(paths):
    """Names of glob rules that match a path opened during this turn."""
    names = []
    for path in paths:
        for name, rule in RULES.items():
            if name in names or rule["alwaysApply"] or not rule["globs"]:
                continue
            if any(hits(path, glob) for glob in rule["globs"]):
                names.append(name)
    return names


def rules_note(paths):
    """Bodies of glob rules that match a path the agent has actually opened."""
    names = active(paths)
    if not names:
        return ""
    blocks = [f'<rule name="{name}">\n{RULES[name]["body"]}\n</rule>' for name in names]
    return (
        "\n<rules>\nThese rules apply to files you have read or edited. Follow them.\n"
        + "\n".join(blocks)
        + "\n</rules>"
    )
