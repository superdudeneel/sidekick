from coding_agent_harness.context import note_path, note_read
from coding_agent_harness.permissions import WorkspaceBoundaryError, resolve_in_workspace
from coding_agent_harness.skills import is_skill_path


def read_file(path: str) -> str:
    """Read a file and return its contents.

    The path must resolve inside the workspace, or inside a skill directory
    (`.sidekick/skills/` in the workspace, or `~/.sidekick/skills/`).
    """
    try:
        target = resolve_in_workspace(path)
    except WorkspaceBoundaryError as error:
        if not is_skill_path(error.resolved):
            return str(error)
        target = error.resolved
    with open(target) as f:
        content = f.read()
    note_path(str(target))
    note_read(str(target))
    return content
