from coding_agent_harness.subagent import TASK_SCHEMA, task
from coding_agent_harness.context import note_read
import subprocess

from coding_agent_harness.skills import read_skill, SKILLS, SKILLS_DIR, is_skill_path
from pathlib import Path

from coding_agent_harness.todos import write_todos, TODO_SCHEMA, TODOS
from coding_agent_harness.context import note_path
from coding_agent_harness.permissions import (
    WorkspaceBoundaryError,
    resolve_in_workspace,
    workspace_root,
)

from glob import iglob

def bash(command, timeout=120):
    """Run a shell command with its working directory locked to the workspace.

    This does not sandbox the command. The shell can still read and write any
    path the process can access.
    """
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True,
            text=True, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL, timeout=timeout,
            cwd=workspace_root(),
        )
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout}s."
    return ((result.stdout or "") + (result.stderr or "")) or "(no output)"

def glob(pattern: str, path: str = "."):
    """Find files matching a glob pattern inside the workspace."""
    try:
        root = resolve_in_workspace(path)
    except WorkspaceBoundaryError as err:
        return str(err)

    matches = []

    for file in iglob(pattern, root_dir = root, recursive = True):
        try:
            target = resolve_in_workspace(str(root / file))

        except WorkspaceBoundaryError:
            continue

        if target.is_file():
            matches.append(str(target.relative_to(workspace_root())))

        if len(matches) > 200:
            break

    return "\n".join(matches) or "No matching file found"

def grep(
    pattern: str,
    path: str = ".",
    include: str = "**/*",
    ignore_case: bool = False,
    context: int = 0,
) -> str:
    """Search file contents using regular expressions."""
    try:
        target = resolve_in_workspace(path)
    except WorkspaceBoundaryError as error:
        return str(error)

    command = [
        "rg",
        "--no-config",
        "--line-number",
        "--with-filename",
        "--color", "never",
        "--max-count", "50",
        "--glob", include,
        "--context", str(context),
    ]

    if ignore_case:
        command.append("--ignore-case")

    command.extend(["--", pattern, str(target)])

    try:
        result = subprocess.run(
            command,
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=workspace_root(),
            timeout=30,
        )
    except FileNotFoundError:
        return "Error: ripgrep (rg) is not installed."
    except subprocess.TimeoutExpired:
        return "Search timed out."

    if result.returncode == 1:
        return "No matches found."

    if result.returncode != 0:
        return result.stderr

    output = result.stdout

    if len(output) > 20000:
        return output[:20000] + "\n[Output truncated]"

    return output

def _writable(path: str) -> Path | str:
    try:
        return resolve_in_workspace(path)
    except WorkspaceBoundaryError as error:
        return str(error)

def write_file(path: str, content: str) -> str:
    """Create a file, or overwrite it if it already exists."""
    target = _writable(path)
    if isinstance(target, str):
        return target
    with open(target, "w") as f:
        f.write(content)
    note_path(str(target))
    return f"Wrote {path}"

def str_replace(path, old_str, new_str, allow_multi_edit=False):
    """Swap exact text in a file. old_str must match exactly once."""
    target = _writable(path)
    if isinstance(target, str):
        return target
    with open(target) as f:
        content = f.read()
    note_path(str(target))

    count = content.count(old_str)
    if count == 0:
        return f"Error: old_str was not found in {path}"
    if count > 1 and not allow_multi_edit:
        return (
            f"Error: old_str matches {count} times in {path}. "
            "Add surrounding lines to make it unique, "
            "or set allow_multi_edit to replace them all."
        )

    with open(target, "w") as f:
        f.write(content.replace(old_str, new_str))
    return f"Replaced {count} match(es) in {path}"

def read_file(path: str) -> str:
    """Read a file and return its contents.

    The path must resolve inside the workspace, or inside a skill directory
    (`.sidekick/skills/` in the workspace, or `~/.sidekick/skills/`).
    """
    try:
        target = resolve_in_workspace(path)
    except WorkspaceBoundaryError as error:
        if not is_skill_path(error.resolved):
            return str(error)
        target = error.resolved
    with open(target) as f:
        content = f.read()
    note_path(str(target))
    note_read(str(target))
    return content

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
    "glob": glob,
    "grep": grep
}