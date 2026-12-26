import os
import subprocess
import json
import time
from openai import RateLimitError

from coding_agent_harness.tools.tools import TOOL_SCHEMAS, TOOLS
import coding_agent_harness.config as config
from coding_agent_harness.skills import skills_prompt, SKILLS, SKILLS_DIR
from coding_agent_harness.agents_md import load_rules
from coding_agent_harness.rules import rules_prompt
from coding_agent_harness.permissions import workspace_root
from coding_agent_harness.global_agents_md import load_global_instructions
from coding_agent_harness.subagent import sub_agents_prompt


from openai import OpenAI
from dotenv import load_dotenv
from pathlib import Path
from langsmith.wrappers import wrap_openai

load_dotenv(Path.home() / ".sidekick" / ".env")

API_KEY = os.environ.get("OPENAI_API_KEY")
BASE_URL = os.environ.get("OPENAI_BASE_URL")

client = wrap_openai(OpenAI(api_key=API_KEY, base_url= BASE_URL, max_retries=0))

SYSTEM_PROMPT = f"""
You are a coding agent. Your job is to code. Always code.
Use the bash tool to inspect files.
Use write_file to create files and str_replace to edit them.
Answer back to the user once exploration is done.

For any task that takes more than one step, call write_todos first and plan it
out. Send the whole list every time you call it - it replaces the old one.
Keep exactly one task in_progress, mark it done the moment it is finished, and
move the next one to in_progress in the same call. Do not batch up completions
at the end. Skip the tool entirely for single-step tasks; it is noise there.

The current list is injected back to you every turn inside <todos> tags, so
that block - not the transcript - is the truth about where you are.

Long tool output is cut short, and the whole thing is written under
`.sidekick/tmp/` in the workspace. The path is given at the cut. Page through
it with head, tail, sed -n or grep rather than asking for it again. That file
only exists for the current turn, so read it now or re-run the command later.

Your current working directory is: {workspace_root()}

read_file, write_file, and str_replace only work inside that directory.
A path that leaves it, via .., an absolute path, or a symlink, is rejected.
read_skill may also read `.sidekick/skills/` in the workspace and
`~/.sidekick/skills/`. bash starts in this directory, but it is not sandboxed:
a command can still read or write anything the process can.

Before implementing a bug fix:
- Reproduce the reported issue.
- Identify the root cause.
- Inspect downstream code that consumes the affected values.
- Implement the fix.
- Verify the original issue and relevant edge cases.
- Run existing regression tests.

{load_global_instructions()}

{load_rules()}

{rules_prompt()}

You have skills available. Each one is a set of instructions for a task.
If a skill matches what the user wants, call read_skill first and follow it.

{skills_prompt()}

You also have Custom Subagents available with you. Spawn them with the task tool. Spawn them at the right time, the right place...
These are the subagents available to you

{sub_agents_prompt()}
"""


def call_llm(messages: list, tools=None):

    for attempt in range(5):
        try:
            response = client.chat.completions.create(
                model=config.MODEL,
                messages=messages,
                tools=tools or TOOL_SCHEMAS,
                tool_choice="auto"
            )
            break

        except RateLimitError as exc:
            if attempt == 4:
                raise

            delay = 15 * (2 ** attempt)

            retry_after = exc.response.headers.get("retry-after")
            if retry_after and retry_after.isdigit():
                delay = max(delay, int(retry_after))

            print(f"Rate limited. Retrying in {delay}s...")
            time.sleep(delay)

    # Continue with your existing response processing
    message = response.choices[0].message

    completion_details = response.usage.completion_tokens_details
    prompt_details = response.usage.prompt_tokens_details

    usage = {
        "prompt_tokens": response.usage.prompt_tokens,
        "completion_tokens": response.usage.completion_tokens,
        "reasoning_tokens": getattr(completion_details, "reasoning_tokens", None),
        "cached_tokens": getattr(prompt_details, "cached_tokens", None),
    }

    return message, usage

if __name__ == "__main__":
    user_input = input("Enter your prompt> ")

    message, usage = call_llm([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_input},
    ])

    print("\nAgent: ", message.content, "\n")

    if message.tool_calls:
        tool_call = message.tool_calls[0]
        args = json.loads(tool_call.function.arguments)
        result = TOOLS[tool_call.function.name](**args)
        print("Tool: ", tool_call.function.name, args)
        print(result, "\n")

    print(usage)