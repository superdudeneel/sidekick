from coding_agent_harness.subagent import TASK_SCHEMA, task
from coding_agent_harness.context import note_read
import subprocess
import os

from coding_agent_harness.skills import read_skill, SKILLS, SKILLS_DIR
from pathlib import Path

from coding_agent_harness.todos import write_todos, TODO_SCHEMA, TODOS
from coding_agent_harness.rules import read_rule

def bash(command, timeout=120):
    """Run a shell command"""
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True,
            text=True, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout}s."
    return ((result.stdout or "") + (result.stderr or "")) or "(no output)"

def write_file(path: str, content: str) -> str:
    """Create a file, or overwrite it if it already exists."""
    with open(path, "w") as f:
        f.write(content)
    return f"Wrote {path}"

def str_replace(path, old_str, new_str, allow_multi_edit=False):
    """Swap exact text in a file. old_str must match exactly once."""
    with open(path) as f:
        content = f.read()

    count = content.count(old_str)
    if count == 0:
        return f"Error: old_str was not found in {path}"
    if count > 1 and not allow_multi_edit:
        return (
            f"Error: old_str matches {count} times in {path}. "
            "Add surrounding lines to make it unique, "
            "or set allow_multi_edit to replace them all."
        )

    with open(path, "w") as f:
        f.write(content.replace(old_str, new_str))
    return f"Replaced {count} match(es) in {path}"

def read_file(path: str) -> str:
    """Read a file and return its contents"""
    note_read(path)
    with open(path) as f:
        return f.read()

TOOL_SCHEMAS = [
{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a command in Windows cmd.exe (not bash/PowerShell; no heredocs). Returns stdout and stderr.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "shell command to run"
                }
            },
            "required": ["command"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Read a file and return its contents",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "path to the file"
                }
            },
            "required": ["path"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "read_skill",
        "description": "Read a skill and return its contents",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "skill name"
                }
            },
            "required": ["name"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "read_rule",
        "description": "Read a rule and return its contents when the path matches",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "rule name"
                }
            },
            "required": ["name"]
        }
    }
},
{
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create a file, or overwrite it if it already exists.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File to write"},
                    "content": {"type": "string", "description": "The full contents"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "str_replace",
            "description": (
                "Replace exact text in a file. old_str must appear exactly once, "
                "so include surrounding lines if needed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File to edit"},
                    "old_str": {"type": "string", "description": "Exact text to find"},
                    "new_str": {"type": "string", "description": "Text to put in its place"},
                    "allow_multi_edit": {
                        "type": "boolean",
                        "description": "Replace every match instead of failing",
                    },
                },
                "required": ["path", "old_str", "new_str"],
            },
        },
    },

    TODO_SCHEMA,
    TASK_SCHEMA
]

TOOLS = {
    "read_file": read_file,
    "bash": bash,
    "read_skill": read_skill,
    "write_file": write_file,
    "str_replace": str_replace,
    "write_todos": write_todos,
    "task": task,
    "read_rule": read_rule
}