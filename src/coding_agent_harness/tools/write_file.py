from coding_agent_harness.context import note_path
from coding_agent_harness.tools.paths import writable


def write_file(path: str, content: str) -> str:
    """Create a file, or overwrite it if it already exists."""
    target = writable(path)
    if isinstance(target, str):
        return target
    with open(target, "w") as f:
        f.write(content)
    note_path(str(target))
    return f"Wrote {path}"
