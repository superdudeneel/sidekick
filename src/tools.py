import subprocess
import os

from skills import read_skill, SKILLS, SKILLS_DIR

def bash(command):
    """Run a shell command"""
    result = subprocess.run(command, shell = True, capture_output = True, text = True)
    return (result.stdout + result.stderr) or "(no output)"

def read_file(path: str) -> str:
    """Read a file and return its contents"""
    with open(path) as f:
        return f.read()

TOOL_SCHEMAS = [
{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "run a shell command and return its output",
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
        "name": "read_skills",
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
]

TOOLS = {
    "read_file": read_file,
    "bash": bash,
    "read_skills": read_skill
}