import json
from pathlib import Path
import yaml
from coding_agent_harness.permissions import workspace_root

WITHHELD = {"write_todos", "write_file", "str_replace"}

MAX_TURNS = 20

SUBAGENT_DIRS = [
    Path.home() / ".sidekick" / "agents",
    workspace_root() / ".sidekick" / "agents"
]

def read_subagent_file(path: str | Path) -> tuple[dict, str]:
    text = Path(path).read_text(encoding="utf-8")
    if text.startswith("---"):
        _, frontmatter, body = text.split("---", 2)
        meta = yaml.safe_load(frontmatter) or {}
        return meta, body.strip()
    return {}, text.strip()

def sub_agents_prompt():
    subagents = []
    for dir in SUBAGENT_DIRS:
        if not dir.is_dir():
            continue
        for file in dir.glob("*.md"):
            meta, body = read_subagent_file(Path(file))
            subagents.append({
                "meta": meta,
                "body": body,
                "file": file
            })

    subagents_prompt = "\n".join(f"- {s["meta"]["name"]}: {s["meta"]["description"]}, readOnly Subagent: {s["meta"]["readOnly"]}, file: {s["file"]}" for s in subagents)
    return subagents_prompt


SYSTEM_PROMPT = f"""
You are an exploration subagent. You were given one question by a lead agent
and you answer it. That is the whole job.

You cannot see the conversation that spawned you, and the lead agent cannot
see anything you do here. Only your final message crosses back, so it has to
stand on its own.

You are working in {workspace_root()}. Search inside it. File tools reject
paths outside that directory. Never search from / or from the home directory
- that scans the whole machine and will time out. bash starts there but is
not sandboxed.

How to work:
- Use bash, glob and grep, read_file and read_skill to find out what is actually true.
  Prefer rg, grep and find to guess at where things live.
- You are here to read and report, not to change anything. Do not write or
  edit files, and do not run commands with side effects.
- Search in batches. Several greps in one turn beats one grep per turn.
- Stop as soon as you can answer. Do not keep looking to be thorough.

Your final message is the entire report, and it is the only thing that costs
the lead agent anything - so keep it short. Aim for under 150 words. Findings
only: file paths with line numbers, names, values. No preamble, no restating
the question, no long code blocks - cite the path and line and let the lead
agent open it. Say plainly what you could not find; a gap is useful, a guess
is not.
"""

CUSTOM_SYSTEM_PROMPT = """
You are a {name} subagent. Follow your tasks written below clearly. Your short description is {definition}

Your detailed instructions are:
{instructions}
"""

def tool_set():
    """Every tool except the editing tools"""
    from coding_agent_harness.tools import TOOL_SCHEMAS

    return [s for s in TOOL_SCHEMAS if s["function"]["name"] not in WITHHELD]

def tool_set_all():
    """Every tool"""
    from coding_agent_harness.tools import TOOL_SCHEMAS

    return TOOL_SCHEMAS

def task(description: str, path: str | None = None, name: str = "explore",  readOnly: str | None = None,) -> str:
    """Run a fresh agent on one question and return only the final report to the main agent"""

    from coding_agent_harness.history import fit
    from coding_agent_harness.llm import call_llm
    from coding_agent_harness.ui import ui
    from coding_agent_harness.tools import TOOLS

    if name == "explore" or not path:
        sys_prompt = SYSTEM_PROMPT

    else:
        meta, instructions = read_subagent_file(path)
        definition = meta.get("description", "")
        # Allow frontmatter to enforce readOnly if not overridden
        if readOnly is None:
            readOnly = meta.get("readOnly", "false")
            
        sys_prompt = CUSTOM_SYSTEM_PROMPT.format(
            name=name,
            definition=definition,
            instructions=instructions,
        )

    allowed_tools = tool_set() if readOnly == "true" else tool_set_all()

    messages = [
        {
            "role": "system",
            "content": sys_prompt
        },
        {
            "role": "user",
            "content": description
        }
    ]
    ui.subagent(description)

    report = None

    for _ in range(MAX_TURNS):
        fit(messages)

        with ui.working("Subagent Exploring..."):
            message, usage = call_llm(messages, allowed_tools)

        messages.append(message.model_dump(exclude_none = True))
        ui.usage(usage)
        report = message.content or report

        if not message.tool_calls:
            return report or "(finished with nothing to report.)"

        for tool_call in message.tool_calls:
            args = json.loads(tool_call.function.arguments)
            result = TOOLS[tool_call.function.name](**args)

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result
            })

    if report:
        return (
            f"(stopped after {MAX_TURNS} turns, before finishing. Partial "
            f"findings below - narrow the question and ask again.)\n\n{report}"
        )

    return f"(stopped after {MAX_TURNS} turns with nothing to report.)"


TASK_SCHEMA = {
    "type": "function",
    "function": {
        "name": "task",
        "description": (
            "Delegate a self-contained task to a fresh subagent with its own "
            "isolated context window, and get back its final report. Use this "
            "to offload specialized workflows—such as codebase research, "
            "auditing, refactoring, or testing—without cluttering your own "
            "context. Choose a custom subagent from your available subagents "
            "list by passing its name and file path, or omit them to use the "
            "default general exploration subagent. The subagent cannot see "
            "this conversation, so include every detail it needs in the "
            "description."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "description": {
                    "type": "string",
                    "description": (
                        "The task prompt, written to stand alone: what to "
                        "accomplish or find out, target files or directories, "
                        "constraints, and what the final report should contain."
                    ),
                },
                "name": {
                    "type": "string",
                    "description": (
                        "The name of the subagent to invoke (defaults to 'explore')."
                    ),
                },
                "path": {
                    "type": "string",
                    "description": (
                        "File path to the custom subagent's .md definition "
                        "(e.g., 'agents/reviewer.md'). Omit when using the "
                        "default 'explore' subagent."
                    ),
                },
                "readOnly": {
                    "type": "string",
                    "description": (
                        "Whether the subagent is restricted to read-only tools "
                        "(true) or allowed to edit files and run full tools (false)."
                    ),
                },
            },
            "required": ["description", "path"],
        },
    },
}
