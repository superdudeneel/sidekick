---
title: SWE-bench Lite
description: Generate a patch in a disposable checkout, grade it separately and account for every selected issue.
---

Generation asks Sidekick to solve an issue. Grading applies a saved patch in the benchmark environment and checks the resulting behavior. A nonempty patch earns the generation status `generated`. Only the grader can mark an issue resolved.

## 1. Prepare the environment

Complete the [quick start](quickstart.html) with a working model key. Start Docker with Linux containers enabled. Run from the project root.

~~~powershell
uv sync --locked
docker build -f evals/Dockerfile -t sidekick-eval .
~~~

Rebuild after changing the agent, dependencies, Dockerfile or `evals/run_agent.py`. The host runs `evals/run_swebench.py` directly.

> **Before generating**  
> Generation uses real model calls and overwrites both result files. The checkout may already contain sample predictions. To grade those directly, skip to step 3. The container receives model credentials, so use a limited evaluation key and trusted tasks.

## 2. Generate patches

Preserve earlier results before running a new experiment.

~~~powershell
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
if (Test-Path evals/results) {
    Copy-Item evals/results "evals/results-$stamp" -Recurse
}
uv run python evals/run_swebench.py
Get-Content evals/results/metrics.jsonl
~~~

The [runner](https://github.com/superdudeneel/sidekick/blob/main/evals/run_swebench.py) shuffles the `princeton-nlp/SWE-bench_Lite` test split with seed 42 and selects five issues. It checks out each base commit in a fresh container and gives the agent up to 1,500 seconds. It collects a Git diff including new files and removes the container.

| File under `evals/results/` | What to check |
| --- | --- |
| `metrics.jsonl` | One status per attempted issue. Look for `generated`, `empty_patch`, `timeout` or `execution_error`. |
| `predictions.jsonl` | Instance ID, agent label and patch for completed generations. Timeouts and execution errors can leave gaps. |

## 3. Grade saved predictions

Use a fresh run ID to avoid reusing a previous grading result. This command grades all supplied predictions with one worker. The grading dataset supplies the evaluation metadata for the harness.

~~~powershell
$run = "sidekick-$(Get-Date -Format yyyyMMdd-HHmmss)"
uv run python -m swebench.harness.run_evaluation `
    --dataset_name SWE-bench/SWE-bench_Lite `
    --predictions_path evals/results/predictions.jsonl `
    --max_workers 1 `
    --run_id $run
~~~

To isolate a failure, include `--instance_ids sympy__sympy-17139` if that ID is in the predictions file. Grading saved patches does not invoke the model. See the [SWE-bench evaluation guide](https://www.swebench.com/SWE-bench/guides/evaluation/) for harness details.

## 4. Interpret the report

For the default agent label, inspect the report in the project root.

~~~powershell
Get-Content "sidekick-v1.$run.json" -Raw | ConvertFrom-Json |
    Select-Object submitted_instances, completed_instances, resolved_instances, unresolved_ids
~~~

For a failing issue, open `logs/run_evaluation/<run-id>/sidekick-v1/<instance-id>/`. Compare `report.json` with `test_output.txt` to distinguish a remaining regression from a setup failure.

Report **selected, attempted, submitted, completed and resolved** separately. For example, if a report shows three resolutions from four submissions, record that as 3 of 4 submitted issues. Check the selection and generation logs before drawing a conclusion about a five-issue run.

For a repeatable comparison, keep the same issue IDs and record the Git commit, model ID, prompt changes, time limit and per-issue durations. The label `sidekick-v1` alone does not identify the underlying model.
