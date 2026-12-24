MODE = "auto"

READ_ONLY = {
    "grep", "glob", "read_file", "read_skill", "task", "write_todos"
}

WRITE_ONLY = {
    "str_replace",
    "write_file"
}

def set_mode(name: str) -> str:
    global MODE
    if name not in {"auto", "plan", "ask"}:
        return f"Error: unknown mode {name}"

    MODE = name
    return MODE

def schemas():
    from coding_agent_harness.tools import TOOL_SCHEMAS

    if MODE == "auto":
        return TOOL_SCHEMAS

    return [s for s in TOOL_SCHEMAS if s["function"]["name"] in READ_ONLY]