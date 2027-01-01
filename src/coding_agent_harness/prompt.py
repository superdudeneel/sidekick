"""The input line.

`input()` cannot edit a line that has wrapped past the screen width - the
terminal owns the wrapping and readline cannot see it. prompt_toolkit redraws
the line itself, so deleting, word jumps and history all keep working once the
text is longer than the screen.
"""

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.filters import has_completions
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.shortcuts import CompleteStyle
from prompt_toolkit.styles import Style

from coding_agent_harness.home import HOME

HISTORY = HOME / "history"
MODE_WITH_PROMPT = {"/plan", "/ask", "/auto"}

ACCENT = "#5eead4"
MUTED = "#98abae"
SURFACE = "#132022"
INK = "#e6f0ee"
MODE_COLORS = {
    "auto": "#86d9a6",
    "plan": "#f3bd70",
    "ask": "#79cee1",
}

STYLE = Style.from_dict({
    "prompt": f"bold {ACCENT}",
    **{f"prompt.{name}": f"bold {color}" for name, color in MODE_COLORS.items()},
    "bottom-toolbar": f"bg:{SURFACE} {MUTED}",
    "bottom-toolbar bold": f"bg:{SURFACE} bold {ACCENT}",
    "completion-menu.completion": f"bg:{SURFACE} {INK}",
    "completion-menu.completion.current": f"bg:{ACCENT} {SURFACE} bold",
    "completion-menu.meta.completion": f"bg:{SURFACE} {MUTED}",
    "completion-menu.meta.completion.current": f"bg:#244442 {INK}",
    "scrollbar.background": f"bg:{SURFACE}",
    "scrollbar.button": f"bg:{ACCENT}",
})

bindings = KeyBindings()


# macOS sends option-arrow as escape then arrow. Terminals configured to send
# option as meta emit alt-b / alt-f instead, which prompt_toolkit binds itself.
@bindings.add("escape", "left")
def _word_left(event):
    document = event.current_buffer.document
    event.current_buffer.cursor_position += (
        document.find_previous_word_beginning(count=1) or 0
    )


@bindings.add("escape", "right")
def _word_right(event):
    document = event.current_buffer.document
    event.current_buffer.cursor_position += (
        document.find_next_word_ending(count=1) or 0
    )


@bindings.add("escape", "enter")
def _newline(event):
    """Option-enter starts a new line instead of sending the message."""
    event.current_buffer.insert_text("\n")


@bindings.add("enter", filter=has_completions)
def _accept_completion(event):
    """Enter picks the highlighted slash command, or sends a finished one."""
    buf = event.current_buffer
    text = buf.text.strip()
    commands = _commands()
    first = text.split(None, 1)[0] if text else ""
    if text in commands or (first in MODE_WITH_PROMPT and " " in text):
        buf.validate_and_handle()
        return
    state = buf.complete_state
    completion = None
    if state:
        completion = state.current_completion or (state.completions[0] if state.completions else None)
    if completion:
        buf.apply_completion(completion)
        if buf.text.strip() in MODE_WITH_PROMPT:
            buf.insert_text(" ")
        return
    buf.validate_and_handle()


@bindings.add("tab")
def _tab(event):
    """Tab opens the slash-command menu, or moves to the next match."""
    buf = event.current_buffer
    if buf.complete_state:
        buf.complete_next()
    else:
        buf.start_completion(select_first=False)


class SlashCompleter(Completer):
    """Offer slash commands while the line is a single `/...` token."""

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        if "\n" in document.text or not text.startswith("/"):
            return
        token = text.split(None, 1)[0]
        # After `/plan `, the rest of the line is the user's prompt.
        if " " in text and token in MODE_WITH_PROMPT:
            return
        if " " in text:
            return
        for command, description in _commands().items():
            if command.startswith(token):
                yield Completion(
                    command,
                    start_position=-len(token),
                    display=command,
                    display_meta=description,
                )


def _commands():
    from coding_agent_harness.commands import COMMANDS
    return COMMANDS


def current_mode():
    from coding_agent_harness.mode import MODE
    return MODE if MODE in MODE_COLORS else "auto"


def toolbar():
    mode = current_mode()
    return HTML(
        f" <b>{mode}</b>  ·  / commands  ·  tab complete  ·  "
        "↑↓ select  ·  opt-enter newline  ·  ctrl-d exit "
    )


SESSION = None


def read(prompt=None):
    """Read one message. Raises EOFError on ctrl-d, like input() does."""
    global SESSION
    if SESSION is None:
        HISTORY.parent.mkdir(parents=True, exist_ok=True)
        SESSION = PromptSession(
            history=FileHistory(str(HISTORY)),
            key_bindings=bindings,
            style=STYLE,
            completer=SlashCompleter(),
            complete_while_typing=True,
            complete_style=CompleteStyle.COLUMN,
            bottom_toolbar=toolbar,
        )
    if prompt is None:
        mode = current_mode()
        prompt = HTML(f"<prompt.{mode}>{mode} › </prompt.{mode}>")
    elif isinstance(prompt, str):
        prompt = HTML(f"<prompt>{prompt}</prompt>")
    return SESSION.prompt(prompt)
