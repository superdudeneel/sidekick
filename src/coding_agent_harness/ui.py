"""Terminal presentation layer.

Knows nothing about LLMs, providers or tools - it only receives plain strings
and dicts and decides how they look.
"""

import json
from contextlib import contextmanager

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.padding import Padding
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text

import coding_agent_harness.prompt as prompt

ACCENT = "#7aa2f7"
TOOL = "#e0af68"
MUTED = "#565f89"

MAX_TOOL_OUTPUT_LINES = 12

TODO_STYLES = {
    "done": f"{MUTED} strike",
    "in_progress": f"bold {ACCENT}",
    "pending": MUTED,
}

TODO_MARKS = {"pending": " ", "in_progress": "~", "done": "x"}


class UI:
    def __init__(self):
        self.console = Console()

    def banner(self):
        self.console.print()
        self.console.print(
            Rule(Text(" coding agent ", style=f"bold {ACCENT}"), style=MUTED)
        )
        self.console.print(
            Padding(
                Text("opt-enter for a newline  ·  ctrl-d to exit", style=MUTED),
                (0, 0, 0, 2),
            )
        )

    def ask(self):
        """Read one prompt. Returns None on ctrl-d or ctrl-c."""
        self.console.print()
        try:
            return prompt.read("> ").strip()
        except (EOFError, KeyboardInterrupt):
            self.console.print()
            return None

    def agent(self, text):
        self.console.print(
            Padding(
                Group(
                    Text("agent", style=f"bold {ACCENT}"),
                    Padding(Markdown(text.strip()), (1, 0, 0, 0)),
                ),
                (1, 2, 0, 2),
            )
        )

    def tool(self, name, args, result):
        if name == "write_todos" and not str(result).startswith("Error"):
            return self.todos(args.get("todos") or [])

        header = Text.assemble(
            (f"{name} ", f"bold {TOOL}"),
            (self._format_args(args), MUTED),
        )
        self.console.print(
            Padding(
                Panel(
                    Group(header, Rule(style=MUTED), self._format_result(result)),
                    border_style=MUTED,
                    padding=(0, 1),
                ),
                (1, 2, 0, 2),
            )
        )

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
                    Markdown(body or "Compacted."),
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

    def _format_args(self, args):
        if len(args) == 1:
            return str(next(iter(args.values())))
        return json.dumps(args)

    def _format_result(self, result):
        lines = result.strip().splitlines() or ["(no output)"]
        shown = lines[:MAX_TOOL_OUTPUT_LINES]
        body = Text("\n".join(shown), style=MUTED)
        hidden = len(lines) - len(shown)
        if hidden > 0:
            body.append(f"\n… {hidden} more lines", style=f"italic {TOOL}")
        return body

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
