from pathlib import Path

from coding_agent_harness.permissions import (
    WorkspaceBoundaryError,
    resolve_in_workspace,
)


def writable(path: str) -> Path | str:
    """Resolve a workspace path for writing, or return the error text."""
    try:
        return resolve_in_workspace(path)
    except WorkspaceBoundaryError as error:
        return str(error)
