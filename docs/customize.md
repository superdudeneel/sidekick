---
title: Project instructions
description: Give Sidekick persistent repository guidance, file-specific rules and reusable workflows.
---

## Choose where guidance belongs

| Scope | Location |
| --- | --- |
| Personal instructions across projects | `~/.sidekick/AGENTS.md` |
| Shared project conventions | `AGENTS.md` in the workspace root |
| Instructions for matching files | `.sidekick/rules/*.md` |
| A procedure the main agent can load | `.sidekick/skills/<name>/SKILL.md` |
| A specialist with a separate conversation | `.sidekick/agents/*.md` |

Restart Sidekick after adding definitions. Check the startup banner for the project instruction file and rule names.

## Example project instructions

Put stable facts in `AGENTS.md`. For Sidekick itself, a short example would be

~~~text
The Python package lives in src/coding_agent_harness.
Use uv run python -m unittest discover -s tests -v for unit tests.
Report which tests ran and any failures. Leave commits to the user.
~~~

## Apply a rule to tool implementations

Save this as `.sidekick/rules/tools.md`.

~~~markdown
---
name: tool-contracts
description: Keep tool schemas and implementations consistent.
alwaysApply: false
globs:
  - src/coding_agent_harness/tools/**/*.py
---

When changing tool arguments, compare the Python signature with
the schema in tools.py. Include a test for an invalid argument.
~~~

The rule becomes available on the next model call after a matching file is touched by `read_file`, `write_file` or `str_replace`. It lasts for the rest of the turn. Use `alwaysApply: true` for an unconditional rule.

## Package a review procedure

Save this as `.sidekick/skills/review/SKILL.md`.

~~~markdown
---
name: review
description: Review a Python diff for behavioral regressions.
---

Identify the behavior that changed. For each likely regression,
give the file, triggering input and a focused test that would catch it.
~~~

Ask Sidekick to use the review skill on a diff. The model sees the description and can load the full instructions with `read_skill`. A project skill takes precedence over a same-named skill in `~/.sidekick/skills/`.

## Delegate a focused question

Save this as `.sidekick/agents/reviewer.md`.

~~~markdown
---
name: reviewer
description: Check whether tests cover a proposed behavior change.
readOnly: "true"
---

Compare the implementation and its tests. Return one missing
case with the relevant paths and expected result.
~~~

Ask Sidekick to delegate a review of `todos.py` and `tests/test_todos.py` to `reviewer`. Include the exact question because the subagent starts with a fresh conversation.

Keep `"true"` quoted. The implementation compares a string. This hides editing and todo tools from the advertised list while leaving shell access available. See [access limits](cli.html).
