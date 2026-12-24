import subprocess

from coding_agent_harness.permissions import workspace_root


def bash(command, timeout=120):
    """Run a shell command with its working directory locked to the workspace.

    This does not sandbox the command. The shell can still read and write any
    path the process can access.
    """
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True,
            text=True, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL, timeout=timeout,
            cwd=workspace_root(),
        )
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout}s."
    return ((result.stdout or "") + (result.stderr or "")) or "(no output)"
