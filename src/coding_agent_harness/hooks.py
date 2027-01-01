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
    "PostToolUse": [],
    "Stop": [],
}

def run_hook(event, name, args):
    for hook in HOOKS.get(event, []):

        if name not in hook["matcher"]:
            continue

        result = hook["handler"](name, args)

        if result is not None:
            return result

    return None