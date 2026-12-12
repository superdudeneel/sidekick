import json

from llm import SYSTEM_PROMPT, call_llm
from tools import TOOLS
from context import reminder
from todos import active_form
from ui import ui

ui.banner()

messages = [{"role": "system", "content": SYSTEM_PROMPT}]

while True:
    user_input = ui.ask()
    if user_input is None:
        raise SystemExit(0)
    if not user_input:
        continue

    messages.append({"role": "user", "content": user_input})

    while True:
        with ui.working(active_form()):
            message, usage = call_llm(messages + [reminder()])
        messages.append(message.model_dump(exclude_none = True))

        if message.content:
            ui.agent(message.content)
            ui.usage(usage)

        if not message.tool_calls:
            break

        for tool_call in message.tool_calls:
            args = json.loads(tool_call.function.arguments)
            result = TOOLS[tool_call.function.name](**args)
            ui.tool(tool_call.function.name, args, result)

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result
            })

        ui.usage(usage)