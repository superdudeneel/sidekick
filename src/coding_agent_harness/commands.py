from coding_agent_harness.skills import read_skill
from coding_agent_harness import sessions as session
from coding_agent_harness.ui import ui
from coding_agent_harness.compact import compact as compaction
import coding_agent_harness.mode as mode

COMMANDS = {
    "/sessions": "open a past chat",
    "/compact": "summarize the history so far and free up the context window",
    "/plan": "read and propose; do not edit. Add a prompt after it",
    "/ask": "confirm every write and risky command. Add a prompt after it",
    "/auto": "run tools without asking. Add a prompt after it",
}

MODE_COMMANDS = {
    "/plan": "plan",
    "/ask": "ask",
    "/auto": "auto",
}


def split_slash(line):
    """Split `/plan do the thing` into (`/plan`, `do the thing`)."""
    name, _, rest = line.strip().partition(" ")
    return name, rest.strip()

def redraw(messages, label):
    """The screen no longer matches the history, so wipe it and draw again."""
    ui.clear()
    ui.resumed(messages, label)
    ui.replay(messages)
    return messages

def sessions(messages):
    saved = session.all_sessions()
    if not saved:
        ui.note("no saved chats yet")
        return messages

    rows = [f"{s['id']}  {s['title']}" for s in saved]
    choice = ui.pick("open chat", rows)
    if choice is None:
        return messages

    return redraw(session.open_session(saved[choice]["id"]), "opened")

def compact(messages):
    before = len(messages)

    try:
        with ui.working("compacting"):
            compacted = compaction(messages)
    except Exception as failure:  # noqa: BLE001
        # Compaction is one more API call, and it fires when the window is
        # nearly full - the worst moment to lose the session over a rate limit.
        ui.note(f"compaction failed ({type(failure).__name__}); transcript kept as is")
        return messages

    if len(compacted) == before:
        ui.note("nothing old enough to compact yet")
        return messages
    
    session.compacted(compacted)
    ui.compacted(before, compacted)
    return compacted

def handle(command, messages):
    """Run a slash command.

    Returns `(messages, prompt)`. `prompt` is leftover text after a mode
    command, such as `/plan add logging`, and is sent to the agent next.
    """
    name, rest = split_slash(command)

    if name in MODE_COMMANDS:
        chosen = MODE_COMMANDS[name]
        mode.set_mode(chosen)
        ui.mode_changed(chosen)
        return messages, rest or None
    elif name == "/compact":
        return compact(messages), None
    elif name == "/sessions":
        return sessions(messages), None
    elif "/ego-browser" in command:
        content = read_skill("ego-browser")
        messages.append({
            "role": "user",
            "content": f"Here is the skill you should read while performing the task: {content}. No need to now perform the read skill operation"
        })
        return messages, None
    ui.note(f"unknown command · {name}")
    return messages, None
