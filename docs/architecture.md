---
title: Agent architecture
description: Follow one request from terminal input to a tool result, a saved session and a final answer.
---

Both the interactive CLI and the [headless evaluation runner](https://github.com/superdudeneel/sidekick/blob/main/evals/run_agent.py) call `run_turn(messages, user_input)`. The CLI accepts follow-ups. The evaluation runner reads one issue from standard input and leaves the changes in a container for Git to collect.

## Walk through one turn

Suppose you ask where Sidekick handles rate limits.

1. [agent.py](https://github.com/superdudeneel/sidekick/blob/main/src/coding_agent_harness/agent.py) appends the request, resets the list of touched files and prepends a reminder for the next model call.
2. [llm.py](https://github.com/superdudeneel/sidekick/blob/main/src/coding_agent_harness/llm.py) sends messages and the active tool schemas to the model. A possible response requests `grep` with the pattern `RateLimitError`.
3. The loop decodes the arguments and dispatches each call in order through [the tool registry](https://github.com/superdudeneel/sidekick/blob/main/src/coding_agent_harness/tools/tools.py). Each result becomes a tool message linked to its call ID.
4. The loop saves the conversation. The next model call can use the matches to request a file read or explain the retry policy.
5. A response without tool calls ends the loop. Sidekick saves the reply, cleans up temporary output and checks whether history needs compaction.

## Tool reference

| Tool | Behavior |
| --- | --- |
| `glob` | Find files by path pattern. |
| `grep` | Search file contents using a regular expression and optional file filters. |
| `read_file` | Read text before selecting an edit. |
| `write_file` | Write the complete contents of a file. |
| `str_replace` | Replace an exact match. Multiple matches require `allow_multi_edit` or more surrounding text. |
| `bash` | Run a system shell command in the workspace. The default timeout is 120 seconds. |
| `read_skill` | Load a named skill's instructions. |
| `write_todos` | Replace the task list. At most one item can be in progress. |
| `task` | Run a subagent with a fresh transcript and return its report. |

File tools resolve paths before checking the workspace boundary. Skill reads also support the configured skill directories. The shell runs with the process's filesystem access. See [CLI modes](cli.html) before relying on tool restrictions.

## What happens to long conversations?

- **During a turn**, `history.cap` shortens large tool responses and can save full output in `.sidekick/tmp/`.
- **After a turn**, Sidekick removes temporary output and shortens prior tool results in memory.
- **Above 34,000 prompt tokens**, the current 40,000-token window and 85% threshold trigger an automatic compaction check at the end of the turn. The summary prompt asks for the goal, decisions, files, state and next step.

A [subagent](https://github.com/superdudeneel/sidekick/blob/main/src/coding_agent_harness/subagent.py) has its own limit of 20 model calls. If it exhausts the limit, the parent receives a stop message with partial findings when available. Both agents share the working directory.

## Adding a tool

Start in `src/coding_agent_harness/tools/`. Define the callable, register its name and model-facing schema in `tools.py`, then review visibility in `mode.py` and `subagent.py`. Test valid inputs, invalid arguments and any workspace restrictions. [Run the unit suite](testing.html) before trying the tool with a model.
