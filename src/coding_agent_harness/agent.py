from coding_agent_harness.hooks import run_pre_hook, run_post_hooks
from coding_agent_harness.compact import compact, needed
from coding_agent_harness import history
import json

from coding_agent_harness.llm import SYSTEM_PROMPT, call_llm
from coding_agent_harness.tools import TOOLS
from coding_agent_harness.agents_md import status as agents_status
from coding_agent_harness.context import reminder
from coding_agent_harness.rules import active, catalog
from coding_agent_harness.todos import active_form
from coding_agent_harness.ui import ui
from coding_agent_harness.context import TOUCHED
import coding_agent_harness.sessions as sessions
import coding_agent_harness.commands as commands
import coding_agent_harness.mode as mode
from coding_agent_harness.permissions import TOOL_PERMISSIONS, check_permission

from langsmith import traceable

ui.banner()
ui.startup([
    f"AGENTS.md · {agents_status()}",
    *(catalog() or ["rules · none"]),
])

@traceable(name = "sidekick.run", run_type = "chain")
def run_turn(messages, user_input):
        messages.append({"role": "user", "content": user_input})
        TOUCHED.clear()
        announced = set()

        while True:
            with ui.working(active_form()):
                message, usage = call_llm([reminder()] + messages, tools = mode.schemas())
            messages.append(message.model_dump(exclude_none = True))

            if message.content:
                ui.agent(message.content)
                ui.usage(usage)

            if not message.tool_calls:
                sessions.save(messages)
                break

            for tool_call in message.tool_calls:
                args = json.loads(tool_call.function.arguments)

                blocked = run_pre_hook("PreToolUse", tool_call.function.name, args)
                
                if blocked is not None:
                    result = f"Error: Blocked by hook. {blocked}"

                else:
                    try:
                        approval = check_permission(tool_call.function.name, args)
                        if approval == "ask":
                            approved = ui.approve(tool_call.function.name, args)
                            approval = "allow" if approved else "deny"

                        if approval == "allow":
                            result = TOOLS[tool_call.function.name](**args)

                            if not result.startswith("Error: "):
                                feedback = run_post_hooks(tool_call.function.name, args, result)

                                if feedback:
                                    result += "\n\n[PostToolUse]\n"
                                    result += "\n".join(feedback)
                        else:   
                            result = (
                                f"Error: Permission denied for {tool_call.function.name}. "
                                "The operation was not performed. "
                                "Do not retry without user permission."
                            )
                    except KeyError:
                        result = f"Error: unknown tool: {tool_call.function.name}"
                    except TypeError as exc:
                        result = f"Error: invalid arguments for {tool_call.function.name}: {exc}"
                    except Exception as exc:
                        result = f"Error: {tool_call.function.name} failed: {type(exc).__name__}: {exc}"
                        
                ui.tool(tool_call.function.name, args, result)

                spills_before = len(history.SPILLS)
                stored = history.cap(result)
                if stored != result:
                    path = history.SPILLS[-1] if len(history.SPILLS) > spills_before else None
                    ui.capped(min(len(result), history.CAP), len(result), path)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": stored
                })

            sessions.save(messages)

            fresh = [name for name in active(TOUCHED) if name not in announced]
            announced.update(fresh)
            ui.rules(fresh)

            ui.usage(usage)

        spilled = len(history.SPILLS)
        history.sweep()
        ui.cleared(spilled)
        ui.stripped(history.strip(messages))

        if needed(usage):
            before = len(messages)
            with ui.working("compacting"):
                compacted = compact(messages)
            if compacted is not messages:
                ui.compacted(before, compacted)
                messages = compacted
                sessions.compacted(messages)

        return messages

        

def main():
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    while True:
        user_input = ui.ask()
        if user_input is None:
            raise SystemExit(0)
        if not user_input:
            continue

        if user_input.startswith("/"):
            messages, follow = commands.handle(user_input, messages)
            sessions.save(messages)
            if "/ego-browser" in user_input:
                pass
            elif follow:
                user_input = follow
            else:
                continue

        messages = run_turn(messages, user_input)