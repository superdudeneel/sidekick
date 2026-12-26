import os
import sys
from pathlib import Path

workspace = Path.cwd()
os.environ["SIDEKICK_WORKSPACE"] = str(workspace)

# Sidekick currently requires this file during import.
agents_file = workspace / "AGENTS.md"

from coding_agent_harness.agent import run_turn
from coding_agent_harness.llm import SYSTEM_PROMPT


def solve(problem_statement: str):
    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        }
    ]

    prompt = f"""
You are working on an existing software repository.

Resolve the following GitHub issue:

{problem_statement}

Investigate the repository and implement the necessary changes.
Run relevant tests where possible.
Do not modify existing tests or commit your changes.
"""

    return run_turn(messages, prompt)


if __name__ == "__main__":
    problem = sys.stdin.read()
    solve(problem)