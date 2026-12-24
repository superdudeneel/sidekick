from glob import iglob

from coding_agent_harness.permissions import (
    WorkspaceBoundaryError,
    resolve_in_workspace,
    workspace_root,
)


def glob(pattern: str, path: str = "."):
    """Find files matching a glob pattern inside the workspace."""
    try:
        root = resolve_in_workspace(path)
    except WorkspaceBoundaryError as err:
        return str(err)

    matches = []

    for file in iglob(pattern, root_dir = root, recursive = True):
        try:
            target = resolve_in_workspace(str(root / file))

        except WorkspaceBoundaryError:
            continue

        if target.is_file():
            matches.append(str(target.relative_to(workspace_root())))

        if len(matches) > 200:
            break

    return "\n".join(matches) or "No matching file found"
