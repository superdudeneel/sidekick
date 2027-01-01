"""Terminal presentation layer.

Knows nothing about LLMs, providers or tools. It receives plain strings and
dicts, reads the current mode for display, and decides how they look.
"""

import json
import re
import sys
from contextlib import contextmanager

from prompt_toolkit import Application
from prompt_toolkit.application import get_app
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.key_binding.bindings.focus import focus_next, focus_previous
from prompt_toolkit.layout import Dimension, HSplit, Layout, VSplit
from prompt_toolkit.layout.containers import HorizontalAlign
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import Button, Frame, Label, TextArea
from rich.console import Console, Group
from rich.markdown import Markdown
from rich.padding import Padding
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text

import coding_agent_harness.prompt as prompt
import coding_agent_harness.mode as mode

ACCENT = prompt.ACCENT
MUTED = prompt.MUTED
MODE_COLORS = prompt.MODE_COLORS
OK = MODE_COLORS["auto"]
TOOL = MODE_COLORS["plan"]
ASK = MODE_COLORS["ask"]
ERR = "#ff907f"

MODE_HINTS = {
    "auto": "review file edits and shell commands",
    "plan": "read and propose; do not edit",
    "ask": "ask questions about the codebase",
}

TODO_STYLES = {
    "done": f"{MUTED} strike",
    "in_progress": f"bold {ACCENT}",
    "pending": MUTED,
}

TODO_MARKS = {"pending": " ", "in_progress": "~", "done": "x"}


class UI:
    def __init__(self):
        self.console = Console()

    def clear(self):
        """Wipe the screen. A resumed chat redraws from the top."""
        self.console.clear()
        self.banner()

    def banner(self):
        current = mode.MODE if mode.MODE in MODE_COLORS else "auto"
        color = MODE_COLORS[current]
        self.console.print()
        self.console.print(
            Rule(Text(" sidekick ", style=f"bold {ACCENT}"), style=MUTED)
        )
        hint = Text.assemble(
            ("mode ", MUTED),
            (current, f"bold {color}"),
            ("  ·  ", MUTED),
            (MODE_HINTS[current], MUTED),
        )
        self.console.print(Padding(hint, (0, 0, 0, 2)))
        self.console.print(
            Padding(
                Text("/ commands  ·  tab complete  ·  opt-enter newline  ·  ctrl-d exit", style=MUTED),
                (0, 0, 0, 2),
            )
        )

    def resumed(self, messages, label):
        """One line after a chat is loaded back onto the screen."""
        title = ""
        for message in messages:
            content = message.get("content") or ""
            if message.get("role") == "user" and "<summary>" not in content:
                title = " ".join(str(content).split())[:60]
                break
        text = f"{label} · {len(messages)} messages"
        if title:
            text += f" · {title}"
        self.note(text)

    def replay(self, messages):
        """Draw a stored transcript with the same panels as a live turn."""
        pending = []
        for message in messages:
            role = message.get("role")
            content = message.get("content") or ""
            if role == "system":
                continue
            if role == "user":
                if "<summary>" in content:
                    self._summary(content)
                elif content.strip():
                    self._you(content)
            elif role == "assistant":
                if content.strip():
                    self.agent(content)
                pending.extend(message.get("tool_calls") or [])
            elif role == "tool":
                call = pending.pop(0) if pending else None
                name, args = self._call_parts(call)
                self.tool(name, args, content)

    def approve(self, name: str, args: dict) -> bool:
        """Ask for one tool call. Only explicit approval returns True."""
        if not sys.stdin or not sys.stdin.isatty():
            return False

        if name == "write_file":
            title = "Write file"
            preview = f"{args['path']}\nReplaces the entire file if it exists.\n\n{args['content']}"
        elif name == "str_replace":
            title = "Edit file"
            scope = "Replace ALL matches" if args.get("allow_multi_edit") else "Replace one match"
            old = args["old_str"].replace("\n", "\n- ")
            new = args["new_str"].replace("\n", "\n+ ")
            preview = f"{args['path']}\n{scope}\n\n- {old}\n+ {new}"
        elif name == "bash":
            title = "Run shell command"
            preview = args["command"]
        else:
            return False

        deny = Button("Deny", handler=lambda: get_app().exit(result=False))
        approve = Button("Approve", handler=lambda: get_app().exit(result=True))
        # Keep the conversation visible even when the proposed edit is long.
        rows = max(1, min(8, self.console.height // 3))
        body = TextArea(
            text=preview, read_only=True, scrollbar=True,
            wrap_lines=True, height=Dimension(min=1, max=rows), dont_extend_height=True,
        )
        actions = KeyBindings()
        actions.add("left")(lambda event: event.app.layout.focus(deny))
        actions.add("right")(lambda event: event.app.layout.focus(approve))
        buttons = VSplit(
            [deny, approve], padding=2, align=HorizontalAlign.LEFT,
            key_bindings=actions, height=1,
        )
        dialog = Frame(
            title=f" {title} ",
            body=HSplit([
                body,
                Label(" ← → select   Enter confirm   Tab focus   Esc deny", style=MUTED),
                buttons,
            ]),
            width=84,
        )
        keys = KeyBindings()
        keys.add("tab")(focus_next)
        keys.add("s-tab")(focus_previous)

        @keys.add("escape")
        @keys.add("c-c")
        @keys.add("c-d")
        def cancel(event):
            event.app.exit(result=False)

        style = Style.from_dict({
            "frame.label": f"bold {ACCENT}",
            "frame.border": "#547776",
            "text-area": f"bg:{prompt.SURFACE} {prompt.INK}",
            "button": f"bg:#243639 {prompt.INK}",
            "button.focused": f"bg:{ACCENT} {prompt.SURFACE} bold",
            "scrollbar.background": f"bg:{prompt.SURFACE}",
            "scrollbar.button": f"bg:{MUTED}",
        })
        app = Application(
            layout=Layout(dialog, focused_element=deny),
            key_bindings=keys,
            style=style,
            full_screen=False,
            erase_when_done=True,
            mouse_support=True,
        )
        try:
            return app.run() is True
        except (EOFError, KeyboardInterrupt):
            return False

    def pick(self, title, rows):
        """Numbered list. Returns the chosen index, or None if cancelled."""
        self.console.print()
        self.console.print(Padding(Text(title, style=f"bold {ACCENT}"), (0, 0, 0, 2)))
        for index, row in enumerate(rows, start=1):
            self.console.print(Padding(Text(f"{index}  {row}", style=MUTED), (0, 0, 0, 2)))
        self.console.print()
        try:
            raw = prompt.read("# ").strip()
        except (EOFError, KeyboardInterrupt):
            self.console.print()
            return None
        if not raw:
            return None
        try:
            choice = int(raw)
        except ValueError:
            self.note("enter a number from the list")
            return None
        if choice < 1 or choice > len(rows):
            self.note("no row with that number")
            return None
        return choice - 1

    def ask(self):
        """Read one prompt. Returns None on ctrl-d or ctrl-c."""
        self.console.print()
        try:
            return prompt.read().strip()
        except (EOFError, KeyboardInterrupt):
            self.console.print()
            return None

    def agent(self, text):
        self.console.print(
            Padding(
                Group(
                    Text("agent", style=f"bold {ACCENT}"),
                    Padding(Markdown(text.strip(), code_theme="native"), (1, 0, 0, 0)),
                ),
                (1, 2, 0, 2),
            )
        )

    def tool(self, name, args, result):
        if name == "write_todos" and not str(result).startswith("Error"):
            return self.todos(args.get("todos") or [])

        text = str(result or "")
        failed = text.startswith("Error") or text in {
            "Search timed out.",
        } or text.startswith("Command timed out")
        target = self._tool_target(name, args)
        summary = self._tool_summary(name, args, text)
        line = Text.assemble(
            (f"{name}", f"bold {ERR if failed else TOOL}"),
        )
        if target:
            line.append(f"  {target}", style=MUTED)
        if summary:
            line.append("  ·  ", style=MUTED)
            line.append(summary, style=ERR if failed else MUTED)
        self.console.print(Padding(line, (0, 0, 0, 2)))

    def todos(self, todos):
        if not todos:
            body = Text("todo list cleared", style=MUTED)
        else:
            body = Text()
            for todo in todos:
                status = todo.get("status", "pending")
                mark = TODO_MARKS.get(status, " ")
                if body.plain:
                    body.append("\n")
                body.append(f"[{mark}] {todo.get('content', '')}", style=TODO_STYLES.get(status, MUTED))

        self.console.print(
            Padding(
                Panel(
                    body,
                    title=Text("todos", style=f"bold {TOOL}"),
                    title_align="left",
                    border_style=MUTED,
                    padding=(0, 1),
                ),
                (1, 2, 0, 2),
            )
        )

    @contextmanager
    def working(self, label="thinking"):
        with self.console.status(
            Text(label, style=MUTED), spinner="dots", spinner_style=ACCENT
        ):
            yield

    def startup(self, lines):
        """AGENTS.md and the rule catalog, once, under the banner."""
        if not lines:
            return
        self.console.print(Padding(Text("\n".join(lines), style=MUTED), (1, 0, 0, 2)))

    def rules(self, names):
        """Path rules that just attached for this turn."""
        if not names:
            return
        noun = "rule" if len(names) == 1 else "rules"
        self.note(f"{noun} · {', '.join(names)}")

    def note(self, text):
        self.console.print(Padding(Text(text, style=MUTED), (1, 0, 0, 2)))

    def mode_changed(self, name):
        """Shown after /plan, /ask, or /auto. Does not change the mode itself."""
        current = name if name in MODE_COLORS else mode.MODE
        color = MODE_COLORS.get(current, ACCENT)
        hint = MODE_HINTS.get(current, "")
        line = Text.assemble(
            ("mode · ", MUTED),
            (current, f"bold {color}"),
        )
        if hint:
            line.append(f"  ·  {hint}", style=MUTED)
        self.console.print(Padding(line, (1, 0, 0, 2)))

    def capped(self, kept, total, path=None):
        text = f"capped · {kept:,} of {total:,} chars"
        if path:
            text += f" · spilled to {path}"
        else:
            text += " · rest could not be saved"
        self.note(text)

    def stripped(self, count):
        if count:
            noun = "tool result" if count == 1 else "tool results"
            self.note(f"stripped · {count} {noun}")

    def cleared(self, count):
        if count:
            noun = "spilled file" if count == 1 else "spilled files"
            self.note(f"cleared · {count} {noun}")

    def compacted(self, before, messages):
        summary = next(
            (m["content"] for m in messages if "<summary>" in (m.get("content") or "")),
            "",
        )
        body = summary.replace("<summary>", "").replace("</summary>", "").strip()
        self.console.print(
            Padding(
                Panel(
                    Markdown(body or "Compacted.", code_theme="native"),
                    title=Text(
                        f"compacted · {before} → {len(messages)} messages",
                        style=f"bold {TOOL}",
                    ),
                    title_align="left",
                    border_style=TOOL,
                    padding=(0, 1),
                ),
                (1, 2, 0, 2),
            )
        )

    def usage(self, stats):
        parts = " · ".join(
            f"{value:,} {key.replace('_tokens', '')}"
            for key, value in stats.items()
            if value
        )
        if parts:
            self.console.print(Padding(Text(parts, style=MUTED), (1, 0, 0, 2)))

    def _you(self, text):
        self.console.print(
            Padding(
                Group(
                    Text("you", style=f"bold {ACCENT}"),
                    Padding(Markdown(text.strip(), code_theme="native"), (1, 0, 0, 0)),
                ),
                (1, 2, 0, 2),
            )
        )

    def _summary(self, content):
        body = content.replace("<summary>", "").replace("</summary>", "").strip()
        self.console.print(
            Padding(
                Panel(
                    Markdown(body or "Compacted.", code_theme="native"),
                    title=Text("summary", style=f"bold {TOOL}"),
                    title_align="left",
                    border_style=TOOL,
                    padding=(0, 1),
                ),
                (1, 2, 0, 2),
            )
        )

    def _call_parts(self, call):
        if not call:
            return "tool", {}
        function = call.get("function") or {}
        raw = function.get("arguments") or "{}"
        try:
            args = json.loads(raw) if isinstance(raw, str) else raw
        except json.JSONDecodeError:
            args = {"arguments": raw}
        if not isinstance(args, dict):
            args = {"arguments": args}
        return function.get("name") or "tool", args

    def _tool_target(self, name, args):
        if name in {"read_file", "write_file", "str_replace"}:
            value = args.get("path") or ""
        elif name == "glob":
            value = args.get("pattern") or ""
        elif name == "grep":
            value = args.get("pattern") or ""
        elif name == "bash":
            value = args.get("command") or ""
        elif name == "read_skill":
            value = args.get("name") or ""
        elif name == "task":
            value = args.get("name") or "explore"
        else:
            value = self._format_args(args)
        value = " ".join(str(value).split())
        if len(value) > 72:
            return value[:69] + "..."
        return value

    def _format_args(self, args):
        if len(args) == 1:
            text = str(next(iter(args.values())))
        else:
            text = json.dumps(args)
        text = " ".join(text.split())
        if len(text) > 80:
            return text[:77] + "..."
        return text

    def _tool_summary(self, name, args, result):
        text = (result or "").strip()
        if not text:
            return "no output"
        if text.startswith("Error") or text.startswith("Command timed out") or text == "Search timed out.":
            return text.splitlines()[0][:120]

        lines = [line for line in text.splitlines() if line.strip()]

        if name == "glob":
            if text == "No matching file found":
                return "no files"
            n = len(lines)
            extra = "+" if n >= 200 else ""
            noun = "file" if n == 1 else "files"
            return f"{n}{extra} {noun}"

        if name == "grep":
            if text == "No matches found.":
                return "no matches"
            files = set()
            matches = 0
            for line in lines:
                if line in {"--", "[Output truncated]"}:
                    continue
                found = re.search(r"^(.*)[:\-](\d+)[:\-]", line)
                if not found:
                    continue
                files.add(found.group(1))
                if line[len(found.group(1))] == ":":
                    matches += 1
            if matches == 0:
                matches = len([line for line in lines if line not in {"--", "[Output truncated]"}])
            match_noun = "match" if matches == 1 else "matches"
            if files:
                file_noun = "file" if len(files) == 1 else "files"
                return f"{matches} {match_noun} in {len(files)} {file_noun}"
            return f"{matches} {match_noun}"

        if name == "read_file":
            n = len(text.splitlines()) or 1
            noun = "line" if n == 1 else "lines"
            return f"{n} {noun}"

        if name == "read_skill":
            return "loaded"

        if name == "bash":
            if text == "(no output)":
                return "no output"
            n = len(lines)
            noun = "line" if n == 1 else "lines"
            return f"{n} {noun}"

        if name == "write_file":
            return "wrote"

        if name == "str_replace":
            found = re.search(r"Replaced (\d+) match", text)
            if found:
                n = int(found.group(1))
                noun = "match" if n == 1 else "matches"
                return f"{n} {noun}"
            return "edited"

        if name == "task":
            n = len(text.split())
            noun = "word" if n == 1 else "words"
            return f"report · {n} {noun}"

        n = len(lines)
        noun = "line" if n == 1 else "lines"
        return f"{n} {noun}"

    def subagent(self, description):
        """Shown to you, never to the main agent - it only gets the report."""
        self.console.print(
            Padding(
                Panel(
                    Text(description.strip(), style=MUTED),
                    title=Text("subagent · own context", style=f"bold {ACCENT}"),
                    title_align="left",
                    border_style=ACCENT,
                    padding=(0, 1),
                ),
                (1, 2, 0, 4),
            )
        )


ui = UI()
