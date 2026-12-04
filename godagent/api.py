"""Programmatic API: drive GodAgent from your own code instead of the chat UI.

    from godagent import GodAgent

    with GodAgent(god=True) as agent:          # god=True: no approval prompts
        agent.run("open notepad and type hello")
        print(agent.answer)

`on_event(kind, text)` receives the same stream the terminal UI prints
(kinds: "assistant", "tool", "info", "error"...).
"""
import threading
from pathlib import Path

from . import screen as screen_mod
from .agent import SYSTEM, Agent
from .llm import make_backend
from .safety import Safety
from .tools import Toolbox, schemas

__all__ = ["GodAgent", "run"]

class GodAgent:
    """Screen + tools + backend + safety policy, wired together like the CLI does."""

    def __init__(self, model="gpt-6.2-sol", base_url=None, api_key=None, api="auto",
                 reasoning_effort=None, god=False, log_path=None, max_steps=60,
                 max_width=1280, timeout_s=180, kill_switch=True, on_event=None):
        self.settings = {
            "model": model,
            "base_url": base_url or None,
            "api_key": api_key or None,
            "api": api,
            "reasoning_effort": reasoning_effort,
            "timeout_s": timeout_s,
        }
        log = Path(log_path) if log_path else Path.home() / ".godagent" / "audit.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        screen_mod.make_dpi_aware()

        self.cancel = threading.Event()
        self.safety = Safety("god" if god else "ask", str(log), self.cancel)
        self.hotkey = self.safety.start_kill_switch() if kill_switch else False
        self.screen = screen_mod.Screen(max_width)
        self.tools = Toolbox(self.screen, self.cancel)
        self.backend = make_backend(self.settings, SYSTEM, schemas)
        self.on_event = on_event
        self.transcript = []
        self.agent = Agent(self.backend, self.tools, self.safety, self.cancel, self._emit, max_steps)

    @property
    def answer(self):
        """The most recent assistant message."""
        for kind, text in reversed(self.transcript):
            if kind == "assistant":
                return text
        return ""

    def _emit(self, kind, text):
        self.transcript.append((kind, text))
        if self.on_event:
            self.on_event(kind, text)

    def run(self, prompt):
        """Run one task to completion and return the last assistant message."""
        self.cancel.clear()
        self.agent.run(prompt)
        return self.answer

    def stop(self):
        """Ask the agent to stop after the action in flight."""
        self.cancel.set()

    def new_conversation(self):
        """Drop the message history (keeps the screen/tool objects)."""
        self.backend = self.agent.backend = make_backend(self.settings, SYSTEM, schemas)
        self.transcript.clear()

    def close(self):
        self.tools.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

def run(prompt, **kwargs):
    """One-shot helper: build an agent, run a single task, tear it down."""
    with GodAgent(**kwargs) as agent:
        return agent.run(prompt)
