"""GodAgent: an AI agent that sees and controls your screen, with a rich terminal chat UI."""
import argparse
import os
import sys
import threading
from pathlib import Path
import getpass

from . import __version__
from . import screen as screen_mod
from .agent import SYSTEM, Agent
from .commands.clear import clear
from .llm import make_backend
from .safety import Safety
from .ui import UI

__all__ = ["build_parser", "main"]

def resolve_api_key(a):
    if a.api_key:
        return a.api_key
    if os.environ.get("OPENAI_API_KEY"):
        return ""
    if not sys.stdin.isatty():  # piped/non-interactive: nothing to prompt on
        return ""
    try:
        return getpass.getpass("API key (input hidden, Enter to skip for local servers): ").strip()
    except (EOFError, KeyboardInterrupt):
        return ""

def build_parser():
    ap = argparse.ArgumentParser(prog="godagent", description=__doc__)
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    ap.add_argument("--model", default=os.environ.get("GODAGENT_MODEL", "gpt-6.2-sol"))
    ap.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", ""), help="OpenAI-compatible server (Ollama, LM Studio...)")
    ap.add_argument("--api-key", default=os.environ.get("GODAGENT_API_KEY", ""),
                    help="key for a non-OpenAI server (prefer the GODAGENT_API_KEY environment variable: flags show up in shell history)")
    ap.add_argument("--api", choices=["auto", "responses", "chat"], default="auto")
    ap.add_argument("--effort", default=None, help="reasoning effort, if the model supports it")
    ap.add_argument("--god", action="store_true", help="NO approval prompts: every action runs immediately")
    ap.add_argument("--max-steps", type=int, default=60)
    ap.add_argument("--log", default=str(Path.home() / ".godagent" / "audit.jsonl"))
    ap.add_argument("--task", help="run one task and exit instead of an interactive prompt")
    return ap

def main(argv=None):
    a = build_parser().parse_args(argv)
    a.api_key = resolve_api_key(a)

    Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    screen_mod.make_dpi_aware()
    try:
        import pyautogui                           # imported after DPI awareness is set
    except SystemExit as e:                        # on Linux pyautogui exits the process if tkinter is missing
        sys.exit("pyautogui could not start: %s\nLinux: sudo apt install python3-tk python3-dev scrot xclip" % e)
    from .tools import Toolbox, schemas

    cancel = threading.Event()
    safety = Safety("god" if a.god else "ask", a.log, cancel)
    hot = safety.start_kill_switch()
    screen = screen_mod.Screen()
    tools = Toolbox(screen, cancel)
    settings = {"model": a.model, "base_url": a.base_url or None, "api_key": a.api_key or None, "api": a.api, "reasoning_effort": a.effort, "timeout_s": 180}
    backend = make_backend(settings, SYSTEM, schemas)

    ui = UI()
    emit = ui.emit
    clear()
    ui.banner(a.model, a.god, a.log, hot)
    agent = Agent(backend, tools, safety, cancel, emit, a.max_steps)
    try:
        while True:
            try:
                prompt = a.task or ui.ask()
            except (EOFError, KeyboardInterrupt):
                break
            if not prompt:
                continue
            if prompt in ("/quit", "/exit"):
                break
            if prompt == "/help":
                ui.help()
                continue
            if prompt == "/clear":
                ui.clear()
                continue
            if prompt == "/new":
                backend = make_backend(settings, SYSTEM, schemas)
                agent.backend = backend
                emit("info", "new conversation")
                continue
            cancel.clear()
            try:
                agent.run(prompt)
            except pyautogui.FailSafeException:
                emit("error", "Fail-safe: mouse hit a screen corner. Stopped.")
                backend = agent.backend = make_backend(settings, SYSTEM, schemas)
            except KeyboardInterrupt:
                cancel.set()
                emit("info", "Interrupted.")
            except Exception as e:
                emit("error", "%s: %s (conversation reset)" % (type(e).__name__, e))
                backend = agent.backend = make_backend(settings, SYSTEM, schemas)
            if a.task:
                break
            ui.separator()
    finally:
        tools.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
