import subprocess

from langsmith import get_current_run_tree

from coding_agent_harness.permissions import workspace_root


def bash(command, timeout=120):
    run = get_current_run_tree()

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdin=subprocess.DEVNULL,
            timeout=timeout,
            cwd=workspace_root(),
        )
    except subprocess.TimeoutExpired:
        if run is not None:
            run.add_metadata({"outcome": "timeout", "timeout_seconds": timeout})
        return f"Command timed out after {timeout}s."

    if run is not None:
        run.add_metadata({
            "exit_code": result.returncode,
            "outcome": "ok" if result.returncode == 0 else "error",
        })

    return ((result.stdout or "") + (result.stderr or "")) or "(no output)"