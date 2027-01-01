---
title: Quick start
description: Install the CLI with uv, connect a model and verify your first tool call.
---

## 1. Install the project

Install Git, [uv](https://docs.astral.sh/uv/) and [ripgrep](https://github.com/BurntSushi/ripgrep) (`rg` powers content search). Run these commands in PowerShell.

~~~powershell
git clone https://github.com/superdudeneel/sidekick.git
Set-Location sidekick
uv python install 3.13
uv sync --locked
rg --version
~~~

If you already have the repository, start with the Python installation step from its root.

## 2. Connect your model

Choose an endpoint that supports Chat Completions with tool calls. Create the user configuration file outside your checkout. If it already exists, keep the existing settings.

~~~powershell
New-Item -ItemType Directory -Force "$HOME\.sidekick" | Out-Null
notepad "$HOME\.sidekick\.env"
~~~

On macOS or Linux, open `~/.sidekick/.env` in your editor. Replace both placeholders with your provider's values.

~~~text
OPENAI_API_KEY=your-key
OPENAI_BASE_URL=https://your-provider.example/v1
~~~

Check `MODEL` in [config.py](https://github.com/superdudeneel/sidekick/blob/main/src/coding_agent_harness/config.py). The current default is `nvidia/nemotron-3.5-super-vl-120b-a12b`. If your endpoint serves a different model, change that constant to the exact model ID before launching. The CLI reads the model from Python configuration.

## 3. Verify the connection

~~~powershell
uv run sidekick
~~~

At the Sidekick prompt, enter the following.

~~~
/plan Read pyproject.toml and report the Python version requirement
and the entry point for the sidekick command. Do not delegate.
~~~

Check for a file read and an answer containing `>=3.13` and `coding_agent_harness.agent:main`. This uses a real model request and may incur charges. To try the local tests without credentials, see [Testing and tracing](testing.html).

## Work in another repository

Exit with Ctrl+D. From the Sidekick checkout, save its location and switch directories.

~~~powershell
$sidekick = (Get-Location).Path
Set-Location "C:\path\to\your-project"
uv run --project "$sidekick" sidekick
~~~

The launch directory selects the workspace. An existing `SIDEKICK_WORKSPACE` environment variable overrides it. Relative overrides resolve from the launch directory.

## If startup fails

- **Missing key** — Check the filename ends in `.env`, not `.env.txt`. Restart after saving it.
- **Unknown model** — Compare `MODEL` with the models your endpoint accepts. Check the provider's API base path.
- **Search fails** — Run `rg --version` in the terminal that launches Sidekick.
- **Wrong files** — Check `Get-Location` and `$env:SIDEKICK_WORKSPACE` before starting a new session.

[Next, learn how to control a session](cli.html).
