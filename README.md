<div align="center">
  <img src="assets/favicon-white.png" alt="GodAgent Icon" width="180"/>
  <br/>
  
  <h3>An AI-agent god</h3>

  [![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
  [![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
</div>

# GodAgent
An LLM (official `openai` library) that operates your computer: it sees the screen, moves the mouse, types,
runs hidden or visible terminals, and works with files, clipboard and processes.

    pip install -r requirements.txt
    set OPENAI_API_KEY=sk-...            (Windows)   |   export OPENAI_API_KEY=sk-...
    python main.py                       # asks before every action that changes something
    python main.py --god                 # NO approval prompts
    python main.py --task "open notepad and write hello"

Local / compatible servers: `--base-url http://localhost:11434/v1 --model <vision+tools model>`.
`OPENAI_API_KEY` is never sent to a non-OpenAI host.

Linux: `sudo apt install python3-tk python3-dev scrot xclip wmctrl`. X11 only (Wayland blocks synthetic input
and screen capture). macOS: grant Accessibility and Screen Recording to your terminal.

## Stopping it
* `Ctrl+Alt+Shift+Q` (global hotkey), or slam the mouse into any screen corner, or Ctrl+C in the prompt.
* Every action is written to `~/.godagent/audit.jsonl`.

## Safety - read this
* `--god` lets the model do anything your user account can: delete files, run any command, send messages, spend
  money. A web page, document, email or file on screen can contain text that tries to steer the model (prompt
  injection). Do not run `--god` unattended, on your main account, or while sensitive sites are open.
* Default mode asks y / n / always for every tool except read-only ones (screenshot, list, read).
* Screenshots, file contents and command output are sent to your model provider.
* The agent cannot get past UAC / secure-desktop prompts, and does not hide itself: the terminal it runs
  without a window is hidden, but the agent process and its audit log are not.

## Install it as a library
    pip install git+https://github.com/davidleonstr/godagent.git
    pip install .            # add [full] for the rich markdown UI + pynput kill-switch hotkey
    pip install -e .         # editable, for hacking on it
    godagent --help          # or: python -m godagent --help

`python main.py ...` keeps working: it is now a two-line shim over `godagent.cli:main`.

Use it from your own code:

```python
from godagent import GodAgent

with GodAgent(god=True) as agent:          # drop god=True to be asked before every action
    agent.run("open notepad and write hello")
    print(agent.answer)
```

* `on_event(kind, text)` receives the same stream the terminal UI prints (assistant / tool / info / error).
* `agent.stop()` cancels after the action in flight; `agent.new_conversation()` clears the history.
* `godagent.run("...", god=True)` is the one-shot helper.
* Building blocks are exported too: `Screen`, `Toolbox`, `TOOLS`, `schemas`, `Safety`, `UI`, `Agent`,
  `make_backend`, `Sessions`, `run_hidden`, `open_visible`, `clip`. They load lazily, so `import godagent`
  does not pull in pyautogui/openai until you use them.

Packaging: `setup.py` holds the metadata (deps declared there, not the full `pip freeze` in
`requirements.txt`); `pyproject.toml` pins the build backend; `python -m build` or `pip wheel . --no-deps`
produces the wheel.
