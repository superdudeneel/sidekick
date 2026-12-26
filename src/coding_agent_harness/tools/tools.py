from coding_agent_harness.skills import read_skill
from coding_agent_harness.subagent import TASK_SCHEMA, task
from coding_agent_harness.todos import TODO_SCHEMA, write_todos
from coding_agent_harness.tools.bash import bash
from coding_agent_harness.tools.glob import glob
from coding_agent_harness.tools.grep import grep
from coding_agent_harness.tools.read_file import read_file
from coding_agent_harness.tools.str_replace import str_replace
from coding_agent_harness.tools.write_file import write_file

from functools import wraps
from langsmith import traceable, get_current_run_tree

import os

SHELL = "Windows cmd.exe" if os.name == "nt" else "a POSIX shell (/bin/sh)"

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "grep",
            "description": (
                "Search file contents with a regular expression. Returns the "
                "file name, line number and text of each match. Use it to find "
                "definitions, references and imports without reading whole "
                "files. To find files by name, use glob."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": (
                            "Regular expression to search for. Escape special "
                            "characters to match them literally."
                        )
                    },
                    "path": {
                        "type": "string",
                        "description": "File or directory to search. Set it to narrow the results."
                    },
                    "include": {
                        "type": "string",
                        "description": "Only search files matching this glob, e.g. *.py"
                    },
                    "ignore_case": {
                        "type": "boolean",
                        "description": "Match regardless of letter case",
                        "default": False
                    },
                    "context": {
                        "type": "integer",
                        "description": (
                            "Lines to show before and after each match. Raise it "
                            "to see surrounding code without reading the file."
                        ),
                        "default": 0,
                        "minimum": 0,
                        "maximum": 10
                    }
                },
                "required": ["pattern"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "glob",
            "description": (
                "Find files in the workspace by name or path pattern, without "
                "reading them. Use it when you know roughly what a file is "
                "called but not where it is. To search inside files, use grep."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Glob pattern, e.g. **/*.py or src/**/*.json"
                    },
                    "path": {
                        "type": "string",
                        "description": "Directory to search. Defaults to workspace root."
                    }
                },
                "required": ["pattern"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "bash",
            "description": (
                f"Run a command in {SHELL} and return stdout and stderr. "
                "Use only syntax this shell supports. Commands start in the "
                "workspace. Use it for tests, builds, scripts and git. For "
                "searching, reading and editing files, prefer the dedicated "
                "tools. The shell is not sandboxed, so stay inside the workspace "
                "and do not run destructive commands unless the user asked."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "cmd.exe command to run. Quote paths that contain spaces."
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
            "description": (
                "Return the contents of a file. Read a file before editing or "
                "overwriting it. Allowed locations: the workspace, "
                ".sidekick/skills/ in the workspace and ~/.sidekick/skills/. "
                "Other paths, including .. escapes and symlinks that lead "
                "outside, are rejected."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path of the file, inside the workspace or a skill directory"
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
            "description": (
                "Return the contents of a skill, looked up by name. Read a "
                "relevant skill before starting the task it covers. For other "
                "files in a skill directory, use read_file."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Name of the skill, not a file path"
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
            "description": (
                "Create a file in the workspace, or completely overwrite an "
                "existing one. Use it for new files and full rewrites. For a "
                "targeted change, use str_replace. Paths outside the workspace "
                "are rejected."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File to write, inside the workspace"},
                    "content": {
                        "type": "string",
                        "description": "Full file contents, with no placeholders such as 'rest unchanged'"
                    },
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
                "Replace exact text in a workspace file. By default old_str must "
                "appear exactly once. Read the file first and copy the text "
                "exactly, including whitespace and indentation. Paths outside "
                "the workspace are rejected."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File to edit, inside the workspace"},
                    "old_str": {
                        "type": "string",
                        "description": (
                            "Exact text to find, not a regular expression. Add "
                            "surrounding lines to make it unique."
                        )
                    },
                    "new_str": {
                        "type": "string",
                        "description": "Replacement text. An empty string deletes old_str."
                    },
                    "allow_multi_edit": {
                        "type": "boolean",
                        "description": "Replace every match instead of failing when there are several",
                    },
                },
                "required": ["path", "old_str", "new_str"],
            },
        },
    },
    TODO_SCHEMA,
    TASK_SCHEMA,
]

TOOLS = {
    "read_file": read_file,
    "bash": bash,
    "read_skill": read_skill,
    "write_file": write_file,
    "str_replace": str_replace,
    "write_todos": write_todos,
    "task": task,
    "glob": glob,
    "grep": grep,
}

# langsmith tracing of the runs and tool calls
def traced_tool(name, function):
    @traceable(name=name, run_type="tool")
    @wraps(function)
    def invoke(*args, **kwargs):
        result = function(*args, **kwargs)

        # Several Sidekick tools report a failure by returning "Error: ...".
        if isinstance(result, str) and result.startswith("Error:"):
            run = get_current_run_tree()
            if run is not None:
                run.add_metadata({"outcome": "error"})

        return result

    return invoke


TOOLS = {
    name: traced_tool(name, function)
    for name, function in TOOLS.items()
}
