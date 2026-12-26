import json
import subprocess
import time
import uuid
from pathlib import Path

from datasets import load_dataset

from dotenv import load_dotenv

load_dotenv(Path.home() / ".sidekick" / ".env")

RESULTS = Path("evals/results")
RESULTS.mkdir(parents=True, exist_ok=True)

MODEL_NAME = "sidekick-v1"
TIMEOUT = 1500

def command(*args, **kwargs):
    return subprocess.run(
        args,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",  # Add this
        **kwargs,
    ).stdout

def evaluate(instance):
    container = f"sidekick-{uuid.uuid4().hex[:10]}"
    repo = instance["repo"]
    commit = instance["base_commit"]

    start = time.monotonic()

    try:
        command(
            "docker", "run", "-d",
            "--name", container,
            "sidekick-eval",
            "sleep", "infinity",
        )

        def execute(*args):
            return command("docker", "exec", container, *args)

        # Prepare a clean repository at the required commit.
        execute("git", "init")
        execute(
            "git", "fetch", "--depth=1",
            f"https://github.com/{repo}.git",
            commit,
        )
        execute("git", "checkout", "--detach", "FETCH_HEAD")

        had_agents_file = bool(
            execute("git", "ls-files", "AGENTS.md").strip()
        )

        agent_start = time.monotonic()

        command(
            "docker", "exec", "-i",
            "-e", "OPENAI_API_KEY",
            "-e", "OPENAI_BASE_URL",
            "-e", "LANGSMITH_TRACING",
            "-e", "LANGSMITH_API_KEY",
            "-e", "LANGSMITH_AGENT_ENVIRONMENT",
            "-e", "LANGSMITH_AGENT_ID",
            container,
            "python", "/opt/sidekick/run_agent.py",
            input=instance["problem_statement"],
            timeout=TIMEOUT,
        )

        agent_seconds = time.monotonic() - agent_start

        # Include newly created files in the patch.
        execute("git", "add", "-N", ".")

        paths = [".", ":(exclude).sidekick/**"]

        if not had_agents_file:
            paths.append(":(exclude)AGENTS.md")

        patch = execute(
            "git", "diff", "--binary", commit, "--", *paths
        )

        return {
            "instance_id": instance["instance_id"],
            "model_name_or_path": MODEL_NAME,
            "model_patch": patch,
        }, {
            "instance_id": instance["instance_id"],
            "agent_seconds": round(agent_seconds, 2),
            "total_seconds": round(time.monotonic() - start, 2),
            "patch_size": len(patch),
            "status": "generated" if patch.strip() else "empty_patch",
        }

    finally:
        subprocess.run(
            ["docker", "rm", "-f", container],
            capture_output=True,
        )


dataset = load_dataset(
    "princeton-nlp/SWE-bench_Lite",
    split="test",
)

# Reproducible pilot sample.
tasks = dataset.shuffle(seed=42).select(range(1))

with (
    (RESULTS / "predictions.jsonl").open("w") as predictions,
    (RESULTS / "metrics.jsonl").open("w") as metrics,
):
    for task in tasks:
        print(f"Running {task['instance_id']}")

        try:
            prediction, stats = evaluate(task)

        except subprocess.TimeoutExpired:
            stats = {
                "instance_id": task["instance_id"],
                "status": "timeout",
            }

        except subprocess.CalledProcessError as exc:
            print("FAILED COMMAND:", exc.cmd)
            print("STDERR:", exc.stderr)
            print("STDOUT:", exc.stdout)

            stats = {
                "instance_id": task["instance_id"],
                "status": "execution_error",
                "exit_code": exc.returncode,
                "error": exc.stderr,
            }

        else:
            predictions.write(json.dumps(prediction) + "\n")
            predictions.flush()

        metrics.write(json.dumps(stats) + "\n")
        metrics.flush()