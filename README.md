# Sidekick

Sidekick is a minimal coding agent. You talk to it in the terminal. It calls an OpenAI-compatible model, runs tools until the model is done, then waits for the next message in the same conversation.

## How it works

`src/agent.py` keeps one message list for the session. Each turn:

1. Your message is appended.
2. The model is called with the tools below. A short reminder is attached for that call only: the time, the current git branch, the todo list, and any files that changed on disk since the agent last read them.
3. Tool calls run locally and their output goes back to the model.
4. That repeats until the model replies with no tool calls.
5. The prompt returns. Ctrl-D or Ctrl-C exits.

The model name is `MODEL` in `src/config.py`. The system prompt tells the model its working directory and which skills are available.

## Setup

Python 3.13 or newer, and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

Create a `.env` in the repo root:

```
OPENAI_API_KEY=your-key
OPENAI_BASE_URL=https://your-openai-compatible-endpoint
```

`src/skills.py` imports PyYAML. If it is not already installed:

```bash
uv add pyyaml
```

## Run

Start it from `src`, so imports and the `.env` path resolve:

```bash
cd src
uv run agent.py
```

- **Enter** sends the message.
- **Option-Enter** inserts a newline.
- **Enter** on an empty line does nothing.
- **Ctrl-D** or **Ctrl-C** exits.

Replies render as markdown. Tool calls show in a panel, truncated after 12 lines. A `write_todos` update shows as a checklist instead: `[x]` done, `[~]` in progress, `[ ]` pending. While a task is in progress, the spinner uses that task's `activeForm` instead of "thinking". Token usage prints after each model reply.

## Tools

| Tool | Arguments | What it does |
| --- | --- | --- |
| `bash` | `command` | Runs a command in Windows `cmd.exe` and returns stdout and stderr. Times out after 120 seconds. |
| `read_file` | `path` | Returns the contents of a file. Sidekick remembers when the file was read. |
| `write_file` | `path`, `content` | Creates a file, or overwrites it. |
| `str_replace` | `path`, `old_str`, `new_str`, optional `allow_multi_edit` | Replaces exact text. `old_str` must match once, unless `allow_multi_edit` is set. |
| `read_skills` | `name` | Returns the full text of a skill. |
| `write_todos` | `todos` | Replaces the whole task list. |

`bash` uses the shell, so it can read and write whatever the process can. Run Sidekick only in a directory you trust.

If a file changes on disk after `read_file`, the next model call includes a reminder to read it again before editing.

## Todos

For a multi-step task the model records a plan with `write_todos`. It sends the full list every time. Each item has:

- `content`, the task in imperative form (`Fix the parser`)
- `activeForm`, the same task in present continuous (`Fixing the parser`)
- `status`: `pending`, `in_progress`, or `done`

At most one task may be `in_progress`. A second one is rejected and the previous list stays. An empty list clears the plan. The current list is sent back to the model on later calls so it can keep the plan up to date.

## Skills

A skill is a `SKILL.md` file with YAML frontmatter. Sidekick loads every skill it finds in:

- `.sidekick/skills/` in the current working directory
- `~/.sidekick/skills/` in your home directory

```
.sidekick/skills/review/SKILL.md
```

```markdown
---
name: review
description: Review a diff for bugs and missing tests.
---

Read the changed files first. Report concrete bugs, then suggest tests.
```

`name` and `description` are required. Descriptions are listed in the system prompt. When a request matches, the model is told to load that skill with `read_skills` and follow it.

## Layout

```
src/agent.py    conversation and tool loop
src/llm.py      client, system prompt, token usage
src/tools.py    bash, file edits, skills, todos
src/todos.py    task list
src/context.py  time, git branch, stale files, todo reminder
src/skills.py   skill discovery
src/config.py   model name
src/ui.py       terminal rendering
src/prompt.py   multiline input and history
```
