# Sidekick

Sidekick is a minimal coding agent. You talk to it in the terminal. It calls an OpenAI-compatible model, runs tools until the model is done, then waits for the next message in the same conversation.

The project is the directory you start it in. Set `SIDEKICK_WORKSPACE` before you start Sidekick to use a different directory (an absolute path, or one relative to where you start the process). Rules, `AGENTS.md`, and project skills are read from that directory, not from the directory this package lives in.

## How it works

`agent.py` keeps one message list for the conversation. Each turn:

1. Your message is appended. Paths touched on the previous turn are forgotten, so path rules attach only while this turn is exploring them.
2. The model is called with the tools below. A short reminder is attached for that call only: the time, the current git branch, the todo list, files that changed on disk since the agent last read them, and the body of any path rule that matches a file opened earlier in this turn.
3. Tool calls run locally and their output goes back to the model.
4. That repeats until the model replies with no tool calls.
5. The prompt returns. Ctrl-D or Ctrl-C exits.

The model name and context limits are in `src/coding_agent_harness/config.py`. The system prompt includes the working directory, `AGENTS.md`, always-on rules, and the skill list.

Long tool output is cut at 10,000 characters. The rest is written under `.sidekick/tmp/` in the workspace for the rest of that turn, then deleted. After the turn, tool results shrink to a short stub. If the prompt is still past 85% of the context window, the older part of the transcript is replaced with a summary and a recent tail is kept.

## Setup

Python 3.13 or newer, and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

Keys are read from `~/.sidekick/.env`:

```
OPENAI_API_KEY=your-key
OPENAI_BASE_URL=https://your-openai-compatible-endpoint
```

## Run

Start Sidekick from the project you want it to edit. `uv run sidekick` inside this repo makes this repo the project.

```bash
cd path\to\your\project
uv run --project path\to\coding-agent-harness sidekick
```

`AGENTS.md` has to be in that directory. An empty file is fine. A missing file stops startup.

- **Enter** sends the message.
- **Option-Enter** inserts a newline.
- **Enter** on an empty line does nothing.
- **Ctrl-D** or **Ctrl-C** exits.

Under the banner, Sidekick prints whether `AGENTS.md` is loaded, empty, or not found, then one line per rule: `always · name`, or `name · glob`. `rules · none` means `.sidekick/rules/` has no rules.

Replies render as markdown. Tool calls show in a panel, truncated after 12 lines. A `write_todos` update shows as a checklist instead: `[x]` done, `[~]` in progress, `[ ]` pending. While a task is in progress, the spinner uses that task's `activeForm` instead of "thinking". When a path rule attaches, the terminal prints `rule · name` once for that turn. A `task` call shows the question in its own panel. Token usage prints after each model reply. Trimmed output, deleted spill files, stripped tool results, and compaction each print their own note.

## Tools

| Tool | Arguments | What it does |
| --- | --- | --- |
| `bash` | `command` | Runs a command in Windows `cmd.exe` with the working directory set to the workspace, and returns stdout and stderr. Times out after 120 seconds. Not sandboxed: see below. |
| `read_file` | `path` | Returns the contents of a file inside the workspace (or a skill directory). Sidekick remembers when the file was read, and records the path for rule matching. |
| `write_file` | `path`, `content` | Creates a file inside the workspace, or overwrites it. Records the path after the write succeeds. |
| `str_replace` | `path`, `old_str`, `new_str`, optional `allow_multi_edit` | Replaces exact text in a file inside the workspace. `old_str` must match once, unless `allow_multi_edit` is set. Records the path after the file is read. |
| `read_skill` | `name` | Returns the full text of a skill. |
| `write_todos` | `todos` | Replaces the whole task list. |
| `task` | `description` | Asks a fresh subagent one exploration question. It can read and run commands. It cannot edit. Only its final report comes back. It stops after 10 turns. |

## Workspace sandbox

`read_file`, `write_file`, and `str_replace` resolve every path against the workspace and refuse anything that lands outside it. Relative paths start at the workspace root. `..`, absolute paths, and symlinks are resolved first, so a link inside the workspace whose target is outside it is rejected. The tool returns `Error: path is outside workspace: <resolved path>` and does not open the file.

`read_file` and `read_skill` may also read files under `.sidekick/skills/` in the workspace and `~/.sidekick/skills/` in your home directory. A skill file that resolves outside those directories is ignored. Writes stay inside the workspace, including for skills that live under your home directory.

`bash` starts in the workspace. It is not sandboxed: the shell can still read and write any path the process can access, including by absolute path. There is no command filter. Run Sidekick only in a directory you trust with that access.

Spill files for trimmed tool output are created in `.sidekick/tmp/` inside the workspace and removed at the end of the turn.

If a file changes on disk after `read_file`, the next model call includes a reminder to read it again before editing.

## AGENTS.md

`AGENTS.md` in the workspace is copied into the system prompt as persistent project instructions. The startup line reports `loaded`, `empty`, or `not found`.

## Rules

Rules are markdown files in `.sidekick/rules/` of the workspace. Each file has YAML frontmatter. The body, not the frontmatter, is what the model sees.

```markdown
---
name: harness-python
description: Conventions for the harness package
alwaysApply: false
globs:
  - src/**/*.py
---

Keep modules small.
```

| Frontmatter | When it is in the prompt |
| --- | --- |
| `alwaysApply: true` | Every turn, in the system prompt. |
| `globs`, and `alwaysApply` omitted or false | After `read_file`, `write_file`, or `str_replace` opens a matching file. The body is added on the next model call inside `<rules>`, and only for the rest of this user turn. |

Globs are relative to the workspace and use forward slashes. `**` matches any number of directories, including none. A file outside that directory matches nothing.

A rule file with no `name` is skipped.

## Todos

For a multi-step task the model records a plan with `write_todos`. It sends the full list every time. Each item has:

- `content`, the task in imperative form (`Fix the parser`)
- `activeForm`, the same task in present continuous (`Fixing the parser`)
- `status`: `pending`, `in_progress`, or `done`

At most one task may be `in_progress`. A second one is rejected and the previous list stays. An empty list clears the plan. The current list is sent back to the model on later calls so it can keep the plan up to date.

## Skills

A skill is a `SKILL.md` file with YAML frontmatter. Sidekick loads every skill it finds in:

- `.sidekick/skills/` in the workspace
- `~/.sidekick/skills/` in your home directory

The project copy wins when both define the same name.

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

`name` and `description` are required. Descriptions are listed in the system prompt. When a request matches, the model is told to load that skill with `read_skill` and follow it.

## Layout

```
src/coding_agent_harness/agent.py      conversation and tool loop
src/coding_agent_harness/llm.py        client, system prompt, token usage
src/coding_agent_harness/tools/        one module per tool; tools.py holds schemas and the tools dict
src/coding_agent_harness/subagent.py   exploration subagent
src/coding_agent_harness/todos.py      task list
src/coding_agent_harness/context.py    time, git branch, stale files, reminders
src/coding_agent_harness/rules.py      always-on and path rules
src/coding_agent_harness/agents_md.py  AGENTS.md
src/coding_agent_harness/skills.py     skill discovery
src/coding_agent_harness/home.py       ~/.sidekick and the launch directory
src/coding_agent_harness/history.py    cap, strip, and drop tool output
src/coding_agent_harness/permissions.py workspace root and path checks
src/coding_agent_harness/compact.py    summarize the transcript when it is too long
src/coding_agent_harness/config.py     model name and context limits
src/coding_agent_harness/ui.py         terminal rendering
src/coding_agent_harness/prompt.py     multiline input and history
```
