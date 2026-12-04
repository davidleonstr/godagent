"""GodAgent: an AI agent that sees and controls your screen, with a rich terminal chat UI."""

# ── UI layer ────────────────────────────────────────────────────────────────
# Uses `rich` (pip install rich) to render Markdown, panels and colors.
# If rich is not installed, falls back to the original plain ANSI output.
try:
    from rich import box
    from rich.console import Console
    from rich.markdown import Markdown
    from rich.panel import Panel
    from rich.rule import Rule
    from rich.table import Table
    from rich.text import Text
    from rich.theme import Theme
    HAVE_RICH = True
except ImportError:
    HAVE_RICH = False

from .commands.clear import clear

RESULT_MAX_LINES = 12      # tool output is shortened to this many lines in the chat
RESULT_MAX_CHARS = 1500

ANSI = {"assistant": "\033[97m", "tool": "\033[95m", "result": "\033[90m", "info": "\033[93m", "error": "\033[91m"}
ANSI_PREFIX = {"tool": "⚙ ", "result": "  ", "error": "✖ "}

HELP = [
    ("/new", "start a fresh conversation"),
    ("/clear", "clear the screen"),
    ("/help", "show this help"),
    ("/quit", "exit (also /exit, Ctrl+D)"),
]

class UI:
    def __init__(self):
        if HAVE_RICH:
            self.console = Console(theme=Theme({
                "markdown.code": "bold cyan",
                "markdown.code_block": "cyan",
                "markdown.h1": "bold bright_white underline",
                "markdown.h2": "bold bright_white",
                "markdown.link": "underline bright_blue",
            }))

    # -- output ---------------------------------------------------------
    def banner(self, model, god, log, hot):
        if not HAVE_RICH:
            print("GodAgent · model %s · mode %s · log %s" % (model, "GOD (no approvals)" if god else "ask before acting", log))
            print("STOP: %s, or slam the mouse into a screen corner." % ("Ctrl+Alt+Shift+Q" if hot else "mouse into a screen corner (global hotkey unavailable)"))
            print("(install `rich` for markdown rendering: pip install rich)")
            return
        grid = Table.grid(padding=(0, 2))
        grid.add_column(style="dim", justify="right")
        grid.add_column()
        grid.add_row("model", Text(model, style="bold cyan"))
        grid.add_row("mode", Text("GOD · no approvals, every action runs immediately", style="bold red") if god
                     else Text("ask before acting", style="bold green"))
        grid.add_row("log", Text(log, style="dim"))
        grid.add_row("stop", Text(("Ctrl+Alt+Shift+Q" if hot else "(global hotkey unavailable)") + "  or slam the mouse into a screen corner",
                                  style="yellow"))
        grid.add_row("help", Text("/help for commands", style="dim"))
        self.console.print(Panel(grid, title="[bold]⚡ GodAgent[/bold]", title_align="left",
                                 border_style="red" if god else "cyan", box=box.ROUNDED, padding=(1, 2)))

    def help(self):
        if not HAVE_RICH:
            for cmd, desc in HELP:
                print("%-8s %s" % (cmd, desc))
            return
        t = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
        t.add_column(style="bold cyan")
        t.add_column()
        for cmd, desc in HELP:
            t.add_row(cmd, desc)
        self.console.print(Panel(t, title="commands", title_align="left", border_style="dim", box=box.ROUNDED))

    def clear(self):
        clear()

    def emit(self, kind, text):
        text = "" if text is None else str(text)
        if not HAVE_RICH:
            print("%s%s%s\033[0m" % (ANSI.get(kind, ""), ANSI_PREFIX.get(kind, ""), text), flush=True)
            return
        c = self.console
        if kind == "assistant":
            c.print(Panel(Markdown(text, code_theme="monokai"), title="[bold bright_white]GodAgent[/bold bright_white]",
                          title_align="left", border_style="bright_black", box=box.ROUNDED, padding=(1, 2)))
        elif kind == "tool":
            c.print(Text("  ⚙ ", style="bold magenta") + Text(text, style="magenta"))
        elif kind == "result":
            c.print(self._result(text))
        elif kind == "error":
            c.print(Panel(Text(text, style="red"), title="[bold red]✖ error[/bold red]", title_align="left",
                          border_style="red", box=box.ROUNDED))
        elif kind == "info":
            c.print(Text("  ● " + text, style="yellow"))
        else:
            c.print(Text(text))

    def _result(self, text):
        lines = text.splitlines() or [""]
        shown = lines[:RESULT_MAX_LINES]
        body = "\n".join(shown)
        cut = len(lines) - len(shown)
        if len(body) > RESULT_MAX_CHARS:
            body, cut = body[:RESULT_MAX_CHARS], max(cut, 1)
        out = Text(body, style="bright_black", no_wrap=False, overflow="fold")
        if cut > 0:
            out.append("\n… (output shortened)", style="italic dim")
        return Panel(out, border_style="bright_black", box=box.MINIMAL, padding=(0, 2))

    def separator(self):
        if HAVE_RICH:
            self.console.print(Rule(style="bright_black"))

    # -- input ----------------------------------------------------------
    def ask(self):
        if HAVE_RICH:
            return self.console.input("\n[bold bright_cyan]you ›[/bold bright_cyan] ").strip()
        return input("\n\033[96myou ›\033[0m ").strip()