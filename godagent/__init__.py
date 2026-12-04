"""GodAgent - an LLM that operates this computer: sees the screen, uses mouse and keyboard, runs commands.

Quick start (library use):

    from godagent import GodAgent
    with GodAgent(god=True) as agent:
        agent.run("open notepad and type hello")
        print(agent.answer)

Quick start (CLI):  `godagent --help`  or  `python -m godagent --help`

The public names below are imported lazily (PEP 562), so `import godagent` stays cheap
and does not pull in pyautogui/mss/openai until you actually use them.
"""
from importlib import import_module

__version__ = "0.1.0"

__all__ = [
    # high level
    "GodAgent", "run", "main",
    # building blocks
    "Agent", "SYSTEM", "Toolbox", "TOOLS", "schemas",
    "Screen", "make_dpi_aware",
    "Safety", "UI", "make_backend",
    "Sessions", "run_hidden", "open_visible", "clip",
]

_EXPORTS = {
    "GodAgent": ("godagent.api", "GodAgent"),
    "run": ("godagent.api", "run"),
    "main": ("godagent.cli", "main"),
    "Agent": ("godagent.agent", "Agent"),
    "SYSTEM": ("godagent.agent", "SYSTEM"),
    "Toolbox": ("godagent.tools", "Toolbox"),
    "TOOLS": ("godagent.tools", "TOOLS"),
    "schemas": ("godagent.tools", "schemas"),
    "Screen": ("godagent.screen", "Screen"),
    "make_dpi_aware": ("godagent.screen", "make_dpi_aware"),
    "Safety": ("godagent.safety", "Safety"),
    "UI": ("godagent.ui", "UI"),
    "make_backend": ("godagent.llm", "make_backend"),
    "Sessions": ("godagent.terminal", "Sessions"),
    "run_hidden": ("godagent.terminal", "run_hidden"),
    "open_visible": ("godagent.terminal", "open_visible"),
    "clip": ("godagent.terminal", "clip"),
}

def __getattr__(name):
    try:
        module, attr = _EXPORTS[name]
    except KeyError:
        raise AttributeError("module %r has no attribute %r" % (__name__, name)) from None
    value = getattr(import_module(module), attr)
    globals()[name] = value                   # cache it for next time
    return value

def __dir__():
    return sorted(set(list(globals()) + __all__))
