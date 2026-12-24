import subprocess

from coding_agent_harness.permissions import (
    WorkspaceBoundaryError,
    resolve_in_workspace,
    workspace_root,
)


def grep(
    pattern: str,
    path: str = ".",
    include: str = "**/*",
    ignore_case: bool = False,
    context: int = 0,
) -> str:
    """Search file contents using regular expressions."""
    try:
        target = resolve_in_workspace(path)
    except WorkspaceBoundaryError as error:
        return str(error)

    command = [
        "rg",
        "--no-config",
        "--line-number",
        "--with-filename",
        "--color", "never",
        "--max-count", "50",
        "--glob", include,
        "--context", str(context),
    ]

    if ignore_case:
        command.append("--ignore-case")

    command.extend(["--", pattern, str(target)])

    try:
        result = subprocess.run(
            command,
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=workspace_root(),
            timeout=30,
        )
    except FileNotFoundError:
        return "Error: ripgrep (rg) is not installed."
    except subprocess.TimeoutExpired:
        return "Search timed out."

    if result.returncode == 1:
        return "No matches found."

    if result.returncode != 0:
        return result.stderr

    output = result.stdout

    if len(output) > 20000:
        return output[:20000] + "\n[Output truncated]"

    return output
