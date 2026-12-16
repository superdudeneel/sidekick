from coding_agent_harness.skills import read_skill
from coding_agent_harness import sessions as session
from coding_agent_harness.ui import ui
from coding_agent_harness.compact import compact as compaction

COMMANDS = {
    "/sessions": "open a past chat",
    "/compact": "summarize the history so far and free up the context window"
}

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
    if command == "/compact":
        return compact(messages)
    elif command == "/sessions":
        return sessions(messages)
    elif "/ego-browser" in command:
        content = read_skill("ego-browser")
        messages.append({
            "role": "user",
            "content": f"Here is the skill you should read while performing the task: {content}. No need to now perform the read skill operation"
        })
        return messages
