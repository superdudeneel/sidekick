import os
import re
from fnmatch import fnmatch
from pathlib import Path

# Working directory when this process started. `bash` can chdir the child
# shell, but the workspace boundary stays put for the session.
_LAUNCH_CWD = Path.cwd().resolve()


class WorkspaceBoundaryError(Exception):
    """A file-tool path resolved outside the workspace."""

    def __init__(self, resolved: Path):
        self.resolved = resolved
        super().__init__(f"Error: path is outside workspace: {resolved}")


def workspace_root() -> Path:
    """Directory file tools are allowed to touch.

    `SIDEKICK_WORKSPACE` when set (absolute, or relative to the launch
    directory). Otherwise the working directory at session start.
    """
    raw = os.environ.get("SIDEKICK_WORKSPACE")
    if not raw:
        return _LAUNCH_CWD
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = _LAUNCH_CWD / path
    return path.resolve()


def resolve_in_workspace(path: str) -> Path:
    """Resolve `path` against the workspace and reject anything outside it.

    Relative paths start at the workspace root. `..` and symlinks are
    resolved before the check, so a link that lands outside the root is
    rejected even when the link itself sits inside it.
    """
    root = workspace_root()
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    try:
        resolved = candidate.resolve()
    except OSError as exc:
        raise WorkspaceBoundaryError(candidate) from exc
    if not resolved.is_relative_to(root):
        raise WorkspaceBoundaryError(resolved)
    return resolved

BASH_RULES = {
    "*": "ask",
    # read-only: let them through
    "ls*": "allow",
    "pwd": "allow",
    "cd *": "allow",
    "echo *": "allow",
    "sort*": "allow",
    "uniq*": "allow",
    "cut *": "allow",
    "basename *": "allow",
    "dirname *": "allow",
    "date*": "allow",
    "env": "allow",
    "cat *": "allow",
    "head *": "allow",
    "tail *": "allow",
    "wc *": "allow",
    "file *": "allow",
    "which *": "allow",
    "grep *": "allow",
    "rg *": "allow",
    "find *": "allow",
    "tree*": "allow",
    "git status*": "allow",
    "git diff*": "allow",
    "git log*": "allow",
    "git show*": "allow",
    "git ls-files*": "allow",
    "pytest*": "allow",
    "python -m pytest*": "allow",
    # risky: never, even if the user says yes
    "rm *": "deny",
    "sudo *": "deny",
    "chmod *": "deny",
    "chown *": "deny",
    "git push*": "deny",
    "git reset*": "deny",
    "git clean*": "deny",
}

TOOL_PERMISSIONS = {
    "read_file": "allow",
    "grep": "allow",
    "glob": "allow",
    "read_skill": "allow",
    "write_todos": "allow",
    "write_file": "ask",
    "str_replace": "ask",
    "bash": "ask",
    "task": "allow",
}

def check_permission(name: str, args: dict) -> str:
    return TOOL_PERMISSIONS.get(name, "deny")

