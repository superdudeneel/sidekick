---
title: Testing and tracing
description: Run the unit suite offline, narrow a failure to one module and inspect a live session with LangSmith.
---

## Run the same suite as CI

From the project root, use a fresh PowerShell session. The placeholder key is scoped to that terminal and its child processes. Close it before starting a live session.

~~~powershell
uv sync --locked
$env:OPENAI_API_KEY = "dummy_key"
uv run python -m unittest discover -s tests -p "test_*.py" -v
~~~

The client is constructed during import. The placeholder lets that step complete. In `test_llm.py` a mock simulates two rate limits followed by success. In `test_subagent.py` a mock supplies the final model reply. Neither test needs a live credential.

The [CI workflow](https://github.com/superdudeneel/sidekick/blob/main/.github/workflows/ci.yml) runs on pushes to `main` using Ubuntu and Python 3.13. A green run checks the unit suite. It does not verify provider connectivity or grade benchmark patches.

## Investigate one failure

Replace the discovery pattern to focus on a single module.

~~~powershell
uv run python -m unittest discover -s tests -p "test_llm.py" -v
~~~

| If the failure involves | Start with |
| --- | --- |
| Retry counts and delays | `test_llm.py` |
| Final delegated reports | `test_subagent.py` |
| Context thresholds | `test_compaction.py` |
| Todo state transitions | `test_todos.py` |
| Exact edits | `test_tools.py` |
| File boundaries and shell working directory | `test_workspace.py` |

## Measure coverage locally

The development dependency group includes `coverage`. Run these in the same test terminal.

~~~powershell
uv run coverage run --branch --source=src/coding_agent_harness -m unittest discover -s tests
uv run coverage report -m
~~~

Use the missing line numbers to find untested branches. For example, check what happens when every retry returns a rate limit.

## Inspect a live turn

> Traces may contain prompts, source text and command output. Use a workspace you can share with the tracing service.

Configure your [LangSmith agent](https://docs.langchain.com/langsmith/create-an-agent) and add these settings to `~/.sidekick/.env` alongside your real model credentials. Substitute your registered agent ID.

~~~text
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your-langsmith-key
LANGSMITH_AGENT_ID=sidekick
LANGSMITH_AGENT_ENVIRONMENT=local
~~~

Start Sidekick in a fresh terminal. Ask it to run `git status --short` in a trusted checkout. Find `sidekick.run` in the local environment and inspect the model request, tool duration and shell exit code. For a delegated question, expand `task` to inspect the nested calls.

Set `LANGSMITH_TRACING=false` and restart to disable tracing. For end-to-end patch quality, continue to [SWE-bench Lite](evals.html).
