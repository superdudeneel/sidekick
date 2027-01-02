from xml.dom import SyntaxErr
from coding_agent_harness.permissions import resolve_in_workspace

def check_python_syntax(name, args, result):
    path = args.get("path", "")

    if not path.endswith(".py"):
        return None

    target = resolve_in_workspace(path)

    try:
        source = target.read_bytes()
        compile(source, str(target), "exec")

    except SyntaxError as e:
        return (
            f"Syntax error in {path} at line {e.lineno}: "
            f"{e.msg}"
        )

    return None

def protect_env(name, args):
    path = args.get("path", "")

    if path.endswith(".env"):
        return "Editing and reading env files is prohibited"

    return None

HOOKS = {
    "PreToolUse": [
        {
            "matcher": {"write_file", "str_replace", "read_file"},
            "handler": protect_env
        }
    ],
    "PostToolUse": [
        {
            "matcher": {"write_file", "str_replace"},
            "handler": check_python_syntax
        }
    ],
    "Stop": [],
}

def run_post_hooks(name, args, result):
    feedback = []

    for hook in HOOKS.get("PostToolUse", []):

        if name not in hook["matcher"]:
            continue

        try:
            output = hook["handler"](name, args, result)

            if output:
                feedback.append(output)

        except Exception as exc:
            feedback.append(
                f"Hook {hook['handler'].__name__} failed: {exc}"
            )

    return feedback

def run_pre_hook(event, name, args):
    for hook in HOOKS.get(event, []):

        if name not in hook["matcher"]:
            continue

        result = hook["handler"](name, args)

        if result is not None:
            return result

    return None