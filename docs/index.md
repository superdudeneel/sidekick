---
title: Sidekick
description: Explore a repository, make a change and run the tests from one terminal conversation.
---

Sidekick connects an OpenAI-compatible model to your working directory. You can follow the files it opens, the commands it runs and the tasks it delegates.

**[Install Sidekick and start a session](quickstart.html)**

## Try a code review in this repository

Start with a question you can check against the source.

~~~
/plan Trace a user prompt from main() to the first tool call.
Name the files and functions involved. Do not delegate or edit.
~~~

Look for `agent.py`, `llm.py` and the tool registry in the answer. Compare the response with the [walkthrough of a turn](architecture.html). Then ask a follow-up in the same session.

~~~
Which errors can occur before the tool function starts?
Show me where each error is handled.
~~~

> **Before you start**  
> Sidekick starts in `/auto`. Shell commands run with your account's access. Use a trusted checkout and review the [limits of each mode](cli.html) before giving the agent a task.

## Choose a guide

| Goal | Guide |
| --- | --- |
| Run Sidekick against another repository | [Quick start](quickstart.html) |
| Switch modes or resume work | [Working in the CLI](cli.html) |
| Teach Sidekick a review procedure | [Project instructions](customize.html) |
| Understand tools, delegation and context limits | [Agent architecture](architecture.html) |
| Reproduce a failure or inspect a model call | [Testing and tracing](testing.html) |
| Generate and grade patches for real issues | [SWE-bench Lite](evals.html) |
