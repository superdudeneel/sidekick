# Sidekick

Sidekick is a minimal coding agent. You talk to it in the terminal. It calls an OpenAI-compatible model, runs tools until the model is done, then waits for the next message in the same conversation.

## How it works

`src/agent.py` keeps one message list for the session. Each turn:

1. Your message is appended.
2. The model is called with the `bash`, `read_file`, and `read_skills` tools.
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

Replies render as markdown. Tool calls show in a panel, truncated after 12 lines. Token usage prints after a round that used tools.

## Tools

| Tool | Arguments | What it does |
| --- | --- | --- |
| `bash` | `command` | Runs a shell command and returns stdout and stderr. |
| `read_file` | `path` | Returns the contents of a file. |
| `read_skills` | `name` | Returns the full text of a skill. |

`bash` uses the shell, so it can read and write whatever the process can. Run Sidekick only in a directory you trust.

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
src/tools.py    bash, read_file, read_skills
src/skills.py   skill discovery
src/config.py   model name
src/ui.py       terminal rendering
src/prompt.py   multiline input and history
```
