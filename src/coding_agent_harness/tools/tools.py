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

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "grep",
            "description": (
                "Search file contents using regular expressions. "
                "Returns matching filenames, line numbers and text. "
                "Use this to locate definitions, references, imports "
                "and specific code without reading entire files."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Regular expression to search for"
                    },
                    "path": {
                        "type": "string",
                        "description": "File or directory to search"
                    },
                    "include": {
                        "type": "string",
                        "description": "File filter, e.g. *.py"
                    },
                    "ignore_case": {
                        "type": "boolean",
                        "default": False
                    },
                    "context": {
                        "type": "integer",
                        "description": "Number of surrounding lines to return",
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
                "Find files by glob patterns inside the workspace. "
                "Use this to locate files without reading their contents. "
                "Supports patterns such as **/*.py and src/**/*.json."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Glob pattern to match files"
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
                "Run a command in Windows cmd.exe (not bash/PowerShell; no heredocs). "
                "Returns stdout and stderr. The working directory is the workspace. "
                "The command is not sandboxed and can still access paths outside it."
            ),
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
            "description": (
                "Read a file and return its contents. The path must resolve inside "
                "the workspace. Also allowed: files under .sidekick/skills/ in the "
                "workspace and ~/.sidekick/skills/. Any other path outside the "
                "workspace is rejected, including .. escapes and symlinks."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "path to the file, inside the workspace or a skill directory"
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
            "name": "write_file",
            "description": (
                "Create a file inside the workspace, or overwrite it if it "
                "already exists. Paths outside the workspace are rejected."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File to write, inside the workspace"},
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
                "Replace exact text in a file inside the workspace. old_str must "
                "appear exactly once, so include surrounding lines if needed. "
                "Paths outside the workspace are rejected."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File to edit, inside the workspace"},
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
