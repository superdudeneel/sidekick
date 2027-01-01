---
title: Working in the CLI
description: Investigate a change, choose when to enable edits and pick up a previous conversation.
---

Type `/` and press Tab to browse commands. Mode changes persist across prompts. Supply a prompt on the same line to switch modes and start work.

| Command | What happens |
| --- | --- |
| `/plan` | Offers search, reads, skills, todos and delegation to the main model. |
| `/ask` | Offers the same tools as `/plan`. Per-command approval prompts are currently absent. |
| `/auto` | Offers all tools, including shell commands and edits. This is the startup default. |
| `/sessions` | Opens a picker for chats saved in the current workspace. |
| `/compact` | Requests a summary of older history while retaining recent context. |

> **Access limits**  
> Modes change the tools advertised to the main model. Delegated agents select their own tools. Even a subagent marked read-only can use the shell. For work that requires an enforced boundary, use an isolated environment with only the files and permissions needed.

## From investigation to a patch

In a clean checkout, start by defining the expected behavior.

~~~
/plan Inspect tests/test_todos.py and the todo implementation.
Find one missing edge case. Propose a test without editing or delegating.
~~~

Review the proposal. If the test is useful, enable edits explicitly.

~~~
/auto Add just that test. Run the todo tests and show the diff.
Leave production code unchanged.
~~~

The shell tool uses the system shell, typically `cmd.exe` on Windows or `/bin/sh` on Linux. To check the work independently, run these commands from another terminal at the repository root with the [test environment](testing.html) configured.

~~~powershell
git status --short
git diff -- tests/test_todos.py
uv run python -m unittest discover -s tests -p "test_todos.py" -v
~~~

## Resume work

Use `/sessions` to reopen a saved conversation. Session files live under `~/.sidekick/sessions/` in a directory derived from the workspace path. Reopening a conversation restores messages. Files on disk remain at their current versions, so ask Sidekick to check the diff before continuing.

Use `/compact` during a long task. Summarization can make an additional model call. Keep critical requirements in [project instructions](customize.html) so they are available in future sessions.
