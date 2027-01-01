# Sidekick

![Sidekick terminal screenshot](./image.png)

Sidekick is a terminal coding agent that uses an OpenAI-compatible model to search a repository, edit files, run commands, and delegate work to subagents. The interactive CLI and the [SWE-bench runner](#swe-bench-lite) share the same `run_turn()` loop.

[Quick start](#quick-start) · [Commands](#commands-and-sessions) · [Tracing](#langsmith-tracing) · [Evaluations](#swe-bench-lite) · [Tools](#tools)

## Quick start

Install Python 3.13+, [uv](https://docs.astral.sh/uv/), Git, and [ripgrep](https://github.com/BurntSushi/ripgrep) for the `grep` tool. Run the following from the repository root.

```powershell
uv sync
```

Create `~/.sidekick/.env` (on Windows, `$HOME\.sidekick\.env`) using [.env.example](.env.example) as a template. Set the credentials for an endpoint that supports Chat Completions with tool calls.

```dotenv
OPENAI_API_KEY=your-key
OPENAI_BASE_URL=https://your-openai-compatible-endpoint
```

The default model is `gemini-3.5-flash-lite`. Set `MODEL` in [config.py](src/coding_agent_harness/config.py) to a model served by your endpoint.

```powershell
uv run sidekick
```

The launch directory becomes the workspace. To work on another project, start Sidekick there using the path to this checkout.

```powershell
cd C:\path\to\your-project
uv run --project C:\path\to\coding-agent-harness sidekick
```

You can also set `SIDEKICK_WORKSPACE` before startup. Relative paths resolve from the launch directory. Project instructions, rules, skills, and subagents come from the selected workspace.

## Commands and sessions

Type `/` and press **Tab** to browse commands. Use **↑/↓** to select, **Enter** to submit, **Esc** then **Enter** for a newline, and **Ctrl-D** or **Ctrl-C** to exit.

| Command | Behavior |
| --- | --- |
| `/plan Trace how a request reaches the parser` | Exposes search, file and skill reads, todos, and delegation to the main agent. |
| `/ask` | Currently exposes the same tools as `/plan`. Per-command approval prompts are not implemented. |
| `/auto Fix the parser and run its tests` | Enables the full tool set, including edits and shell commands. This is the startup default. |
| `/sessions` | Reopens a saved conversation for this workspace. |
| `/compact` | Summarizes older messages and keeps recent context. |

Mode commands accept an optional prompt and stay active across turns. Modes filter the tools advertised to the main model. Subagents select their own tools, and shell commands inherit the process's filesystem access. Use a trusted workspace.

Sessions are saved as JSONL under `~/.sidekick/sessions/<workspace>/`. The terminal displays tool calls, todo progress, token usage, and context cleanup.

## LangSmith tracing

To enable tracing, [connect an existing agent in LangSmith](https://docs.langchain.com/langsmith/create-an-agent) and add these settings to `~/.sidekick/.env`. Use the ID you registered for Sidekick.

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your-langsmith-key
LANGSMITH_AGENT_ID=sidekick
LANGSMITH_AGENT_ENVIRONMENT=local
```

Restart Sidekick and ask it to run `git status --short`. Open the agent's **Local** environment in LangSmith and look for a `sidekick.run` trace. Expand it to inspect model calls, tool durations, and shell exit codes. Calls made by a subagent appear under `task`. Traces can contain prompts, source code, and command output. Set `LANGSMITH_TRACING=false` to disable collection.

## SWE-bench Lite

The runner gives Sidekick a real GitHub issue and the repository at the commit where the bug exists. Sidekick produces a Git patch. The official SWE-bench evaluator applies that patch in a fresh environment and runs the benchmark tests.

### 1. Build the agent image

Start Docker with Linux containers enabled. Run the commands below from the repository root. The runner and grader use the project's existing `.venv` through `uv run`.

```powershell
docker build -f evals/Dockerfile -t sidekick-eval .
```

The [Dockerfile](evals/Dockerfile) installs Python 3.13, Git, ripgrep, Sidekick, and the [headless entry point](evals/run_agent.py). Rebuild after changing the agent source, packaged dependencies, Dockerfile, or headless entry point. The host runs [run_swebench.py](evals/run_swebench.py) directly.

### 2. Generate a patch

**Save any previous results first.** Each run overwrites both JSONL files in `evals/results/`. Generation makes billable model calls if your provider charges for usage.

```powershell
uv run python evals/run_swebench.py
Get-Content evals/results/metrics.jsonl
```

The runner shuffles the `princeton-nlp/SWE-bench_Lite` test split with seed 42 and selects one issue. Change `select(range(1))` to `select(range(10))` for ten sequential tasks. Keep the same instance IDs when comparing agent versions.

For each issue, the runner starts a fresh container, checks out the base commit in `/workspace`, and passes the issue to `run_agent.py` over standard input. It forwards the model and LangSmith settings above. The agent has 1,500 seconds to work. The runner collects the diff, including new files, then removes the container. Some repository tests need dependencies available only in the official grading image.

| Output | Contents |
| --- | --- |
| `evals/results/predictions.jsonl` | The instance ID, agent label (`sidekick-v1`), and patch for each completed generation. |
| `evals/results/metrics.jsonl` | Per-task status, timings and patch length for completed runs, or failure details for `timeout` and `execution_error`. |

A status of `generated` means Sidekick produced a nonempty diff. Check the grader's verdict to see whether it fixed the issue.

### 3. Grade the saved patch

For the included SymPy example, run the following in PowerShell. For another task, use its ID from `predictions.jsonl`. Omit `--instance_ids` to grade all submitted predictions.

```powershell
uv run python -m swebench.harness.run_evaluation `
    --dataset_name SWE-bench/SWE-bench_Lite `
    --predictions_path evals/results/predictions.jsonl `
    --instance_ids sympy__sympy-17139 `
    --max_workers 1 `
    --run_id sidekick-v1-run-1
```

Use **`SWE-bench/SWE-bench_Lite` for grading**. It supplies the image and evaluation script fields required by the installed 5.x harness. The agent label comes from `MODEL_NAME` in the runner. Give each grading attempt a fresh `--run_id` because the evaluator caches results by run and instance. Grading reuses the saved patch without calling the model. [SWE-bench evaluation guide](https://www.swebench.com/SWE-bench/guides/evaluation/)

### 4. Read the result

Open `<agent-label>.<run-id>.json` in the project root. Under `logs/run_evaluation/<run-id>/<agent-label>/<instance-id>/`, inspect `report.json` for individual test outcomes and `test_output.txt` for tracebacks.

**First pilot — `sympy__sympy-17139` was unresolved.** Sidekick passed all 67 previously passing checks and fixed one of the two failing checks. The remaining test, `test__TR56`, raised `ValueError: I is not an integer`. SWE-bench requires every targeted check to pass. The result was **0 of 1 issues resolved**, with 68 of 69 required checks passing.

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| `execution_error` or `timeout` | Inspect the failed command and stderr in the runner output. For HTTP 429, check the provider's quota. Main and subagent model calls retry up to four times with increasing delays. |
| `KeyError: 'image'` | Check the grading dataset name in step 3. The generation dataset lacks the required grading fields. |
| Windows logs show `/testbed\r`, failed Conda activation, or missing `mpmath` | Check the generated `eval.sh` for CRLF endings. Linux expects LF. The pilot used a local workaround in the installed SWE-bench 5.0.2 `harness/run_evaluation.py` by adding `encoding="utf-8", newline="\n"` to the `eval_file.write_text` and `patch_file.write_text` calls. Reinstalling the package can undo this change. Regrade the saved patch with a fresh run ID. |

## How it works

`agent.py` keeps one message list for the conversation. Each turn follows these steps.

1. Your message is appended. Paths touched on the previous turn are forgotten, so path rules attach only while this turn is exploring them.
2. The model is called with the tools below. A short reminder is attached for that call only: the time, the current git branch, the todo list, files that changed on disk since the agent last read them, and the body of any path rule that matches a file opened earlier in this turn.
3. Tool calls run locally and their output goes back to the model.
4. That repeats until the model replies with no tool calls.
5. The prompt returns. Ctrl-D or Ctrl-C exits.

The model name and context limits are in `src/coding_agent_harness/config.py`. The system prompt includes the working directory, `AGENTS.md`, always-on rules, and the skill list.

Long tool output is cut at 10,000 characters. The rest is written under `.sidekick/tmp/` in the workspace for the rest of that turn, then deleted. After the turn, tool results shrink to a short stub. If the prompt is still past 85% of the context window, the older part of the transcript is replaced with a summary and a recent tail is kept.

## Tools

| Tool | Arguments | What it does |
| --- | --- | --- |
| `glob` | `pattern`, optional `path` | Finds workspace files by glob, such as `src/**/*.py`. |
| `grep` | `pattern`, optional `path`, `include`, `ignore_case`, `context` | Searches with ripgrep and returns matching lines with paths and line numbers. |
| `bash` | `command` | Runs in the workspace using Windows `cmd.exe` or POSIX `/bin/sh`. Returns stdout and stderr with a 120-second timeout. |
| `read_file` | `path` | Returns the contents of a file inside the workspace (or a skill directory). Sidekick remembers when the file was read, and records the path for rule matching. |
| `write_file` | `path`, `content` | Creates a file inside the workspace, or overwrites it. Records the path after the write succeeds. |
| `str_replace` | `path`, `old_str`, `new_str`, optional `allow_multi_edit` | Replaces exact text in a file inside the workspace. `old_str` must match once, unless `allow_multi_edit` is set. Records the path after the file is read. |
| `read_skill` | `name` | Returns the full text of a skill. |
| `write_todos` | `todos` | Replaces the whole task list. |
| `task` | `description`, `path`, optional `name`, `readOnly` | Delegates a question to a fresh subagent for up to 20 model calls. Only its report returns to the parent. |

## Workspace access

`read_file`, `write_file`, and `str_replace` resolve every path against the workspace and refuse anything that lands outside it. Relative paths start at the workspace root. `..`, absolute paths, and symlinks are resolved first, so a link inside the workspace whose target is outside it is rejected. The tool returns `Error: path is outside workspace: <resolved path>` and does not open the file.

`read_file` and `read_skill` may also read files under `.sidekick/skills/` in the workspace and `~/.sidekick/skills/` in your home directory. A skill file that resolves outside those directories is ignored. Writes stay inside the workspace, including for skills that live under your home directory.

`bash` starts in the workspace. It is not sandboxed: the shell can still read and write any path the process can access, including by absolute path. There is no command filter. Run Sidekick only in a directory you trust with that access.

Spill files for trimmed tool output are created in `.sidekick/tmp/` inside the workspace and removed at the end of the turn.

If a file changes on disk after `read_file`, the next model call includes a reminder to read it again before editing.

## AGENTS.md

Sidekick loads optional global instructions from `~/.sidekick/AGENTS.md` and project instructions from `<workspace>/AGENTS.md`. The startup banner shows whether the project file is loaded, empty, or missing.

## Rules

Rules are markdown files in `.sidekick/rules/` of the workspace. Each file has YAML frontmatter. The model receives the rule body.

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

For a multi-step task the model records a plan with `write_todos`. It sends the full list every time. Each item has three fields.

- `content`, the task in imperative form (`Fix the parser`)
- `activeForm`, the same task in present continuous (`Fixing the parser`)
- `status`: `pending`, `in_progress`, or `done`

At most one task may be `in_progress`. A second one is rejected and the previous list stays. An empty list clears the plan. The current list is sent back to the model on later calls so it can keep the plan up to date.

## Skills

A skill is a `SKILL.md` file with YAML frontmatter. Sidekick looks for skills in two places.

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

## Custom subagents

The built-in `explore` subagent investigates a question in a fresh conversation. To add a specialist, put a Markdown file in `.sidekick/agents/` for one workspace or `~/.sidekick/agents/` for all projects. For example, save this as `.sidekick/agents/reviewer.md` and restart Sidekick.

```markdown
---
name: reviewer
description: Review changes for regressions and missing tests.
readOnly: "true"
---

Inspect the diff. Report each likely regression with a file, line, and test case.
```

Ask Sidekick to delegate a review to `reviewer`. Keep `"true"` quoted because the tool checks for a string. This setting hides `write_file`, `str_replace`, and `write_todos` from the subagent's tool list. Shell access remains available.

## Layout

```
src/coding_agent_harness/agent.py      conversation and tool loop
src/coding_agent_harness/llm.py        client, system prompt, token usage
src/coding_agent_harness/tools/        one module per tool; tools.py holds schemas and the tools dict
src/coding_agent_harness/subagent.py   built-in and custom subagents
src/coding_agent_harness/commands.py   slash command handling
src/coding_agent_harness/mode.py       tool selection by mode
src/coding_agent_harness/sessions.py   save and resume chats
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
