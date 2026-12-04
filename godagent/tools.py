"""Everything the agent can do. Schemas first, implementation after."""
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

import psutil
import pyautogui
import pyperclip

from . import terminal

pyautogui.FAILSAFE = True        # slamming the mouse into a screen corner raises FailSafeException
pyautogui.PAUSE = 0.03

S, I, N, B = {"type": "string"}, {"type": "integer"}, {"type": "number"}, {"type": "boolean"}
def enum(*v): return {"type": "string", "enum": list(v)}
def array(i): return {"type": "array", "items": i}

TOOLS = {
    "screenshot": ("Look at the screen. Coordinates in all other tools are pixels of the LAST screenshot. "
                   "region [x,y,w,h] zooms into part of the previous screenshot; grid draws a coordinate grid.",
                   {"monitor": I, "region": array(N), "grid": B}, []),
    "screen_info": ("Monitors, screen size and mouse position.", {}, []),
    "mouse_position": ("Current mouse position in screenshot coordinates.", {}, []),
    "click": ("Click at x,y of the last screenshot.",
              {"x": N, "y": N, "button": enum("left", "right", "middle"), "count": I}, ["x", "y"]),
    "mouse_move": ("Move the pointer (hover).", {"x": N, "y": N}, ["x", "y"]),
    "drag": ("Drag with the left button.", {"from_x": N, "from_y": N, "to_x": N, "to_y": N}, ["from_x", "from_y", "to_x", "to_y"]),
    "scroll": ("Scroll the wheel at x,y (positive = up, negative = down).", {"x": N, "y": N, "amount": I}, ["amount"]),
    "type_text": ("Type text at the current focus (any language; long text is pasted).", {"text": S, "enter": B}, ["text"]),
    "press_key": ("Press a key or combo: enter, tab, esc, win, ctrl+c, alt+tab, ctrl+shift+esc ...", {"keys": S, "times": I}, ["keys"]),
    "list_windows": ("Titles of open windows (where supported).", {}, []),
    "focus_window": ("Bring a window to the front by part of its title.", {"title": S}, ["title"]),
    "open": ("Open a file, folder, URL or application with the system default.", {"target": S}, ["target"]),
    "terminal_run": ("Run a shell command in a HIDDEN window and get its output. Windows: PowerShell. Else: sh.",
                     {"command": S, "cwd": S, "timeout": I, "shell": enum("auto", "powershell", "cmd", "bash"), "stdin": S}, ["command"]),
    "terminal_open": ("Open a VISIBLE terminal window the user can watch, optionally running a command in it.",
                      {"command": S, "cwd": S, "keep_open": B}, []),
    "session_start": ("Start a persistent hidden shell (keeps cd, variables, REPLs, ssh...).", {"command": S, "cwd": S}, []),
    "session_send": ("Send a line to a hidden session and read the output.", {"session": S, "text": S, "wait": N}, ["session", "text"]),
    "session_read": ("Read new output of a hidden session.", {"session": S}, ["session"]),
    "session_close": ("Kill a hidden session.", {"session": S}, ["session"]),
    "run_python": ("Run Python code in a fresh hidden interpreter and get its output.", {"code": S, "timeout": I}, ["code"]),
    "read_file": ("Read a text file.", {"path": S, "offset": I, "limit": I}, ["path"]),
    "write_file": ("Write (or append to) a text file; creates folders.", {"path": S, "content": S, "append": B}, ["path", "content"]),
    "list_dir": ("List a folder.", {"path": S}, ["path"]),
    "delete_path": ("Delete a file or folder.", {"path": S}, ["path"]),
    "clipboard_get": ("Read the clipboard text.", {}, []),
    "clipboard_set": ("Set the clipboard text.", {"text": S}, ["text"]),
    "list_processes": ("Running processes, optionally filtered by name.", {"filter": S, "limit": I}, []),
    "kill_process": ("Terminate a process by pid.", {"pid": I, "force": B}, ["pid"]),
    "system_info": ("OS, user, cwd, CPU, memory, disks.", {}, []),
    "wait": ("Pause.", {"seconds": N}, ["seconds"]),
}

def schemas(style):
    out = []
    for name, (desc, props, req) in TOOLS.items():
        fn = {"name": name, "description": desc, "parameters": {"type": "object", "properties": props, "required": req}}
        out.append({"type": "function", "strict": False, **fn} if style == "responses" else {"type": "function", "function": fn})
    return out

class Toolbox:
    def __init__(self, screen, cancel):
        self.screen, self.cancel = screen, cancel
        self.sessions = terminal.Sessions()

    def run(self, name, args):
        if name not in TOOLS:
            raise ValueError("Unknown tool %r" % name)
        props, req = TOOLS[name][1], TOOLS[name][2]
        bad = [k for k in args if k not in props] + ["missing " + k for k in req if k not in args]
        if bad:
            raise ValueError("Bad arguments: %s" % bad)
        if self.cancel.is_set():
            raise RuntimeError("stopped")
        return getattr(self, "_" + name)(**{k: v for k, v in args.items() if v is not None})

    def sleep(self, s):
        if self.cancel.wait(s):
            raise RuntimeError("stopped")

    # ---- screen
    def _screenshot(self, monitor=1, region=None, grid=False):
        if region is not None and len(region) != 4:
            raise ValueError("region needs [x, y, w, h]")
        data, info = self.screen.capture(monitor, region, grid)
        return {"_image": data, **info}

    def _screen_info(self):
        return {"monitors": self.screen.monitors(), "pyautogui_size": list(pyautogui.size()),
                "mouse": list(pyautogui.position())}

    def _mouse_position(self):
        x, y = pyautogui.position()
        return {"x": round((x - self.screen.left) * self.screen.scale), "y": round((y - self.screen.top) * self.screen.scale)}

    # ---- mouse / keyboard
    def _need_shot(self):
        if not self.screen.size[0]:
            raise ValueError("Take a screenshot first; coordinates refer to it")

    def _pt(self, x, y):
        self._need_shot()
        rx, ry = self.screen.to_real(x, y)
        w, h = pyautogui.size()
        if not (0 <= rx < w and 0 <= ry < h):
            raise ValueError("Point is off screen")
        return rx, ry

    def _click(self, x, y, button="left", count=1):
        rx, ry = self._pt(x, y)
        pyautogui.moveTo(rx, ry, duration=0.15)
        pyautogui.click(rx, ry, clicks=max(1, min(count, 3)), interval=0.08, button=button)
        self.sleep(0.4)
        return {"clicked": [x, y]}

    def _mouse_move(self, x, y):
        rx, ry = self._pt(x, y)
        pyautogui.moveTo(rx, ry, duration=0.15)
        return {"moved": [x, y]}

    def _drag(self, from_x, from_y, to_x, to_y):
        ax, ay = self._pt(from_x, from_y)
        bx, by = self._pt(to_x, to_y)
        pyautogui.moveTo(ax, ay, duration=0.15)
        pyautogui.dragTo(bx, by, duration=0.5, button="left")
        self.sleep(0.3)
        return {"dragged": True}

    def _scroll(self, amount, x=None, y=None):
        if x is not None and y is not None:
            pyautogui.moveTo(*self._pt(x, y), duration=0.1)
        pyautogui.scroll(amount * (120 if sys.platform == "win32" else 1))
        self.sleep(0.3)
        return {"scrolled": amount}

    def _type_text(self, text, enter=False):
        if text.isascii() and "\n" not in text and len(text) < 200:
            pyautogui.write(text, interval=0.01)
        else:                                    # unicode / long text: paste, then restore the clipboard
            old = None
            try:
                old = pyperclip.paste()
            except Exception:
                pass
            pyperclip.copy(text)
            pyautogui.hotkey("command" if sys.platform == "darwin" else "ctrl", "v")
            self.sleep(0.3)
            if old is not None:
                pyperclip.copy(old)
        if enter:
            pyautogui.press("enter")
        self.sleep(0.2)
        return {"typed": len(text)}

    def _press_key(self, keys, times=1):
        parts = [k.strip().lower() for k in keys.replace(" ", "").split("+") if k.strip()]
        alias = {"esc": "esc", "escape": "esc", "return": "enter", "del": "delete", "cmd": "command", "super": "win",
                 "meta": "win", "control": "ctrl", "pgup": "pageup", "pgdn": "pagedown"}
        parts = [alias.get(p, p) for p in parts]
        bad = [p for p in parts if p not in pyautogui.KEYBOARD_KEYS]
        if bad:
            raise ValueError("Unknown key(s) %s" % bad)
        for _ in range(max(1, min(times, 50))):
            pyautogui.hotkey(*parts) if len(parts) > 1 else pyautogui.press(parts[0])
        self.sleep(0.3)
        return {"pressed": keys, "times": times}

    # ---- windows / apps
    def _list_windows(self):
        if sys.platform == "win32":
            r = terminal.run_hidden("Get-Process | Where-Object {$_.MainWindowTitle} | Select-Object -ExpandProperty MainWindowTitle", self.cancel)
            return {"windows": [l for l in r["stdout"].splitlines() if l.strip()]}
        if shutil.which("wmctrl"):
            r = terminal.run_hidden("wmctrl -l", self.cancel)
            return {"windows": r["stdout"].splitlines()}
        if sys.platform == "darwin":
            r = terminal.run_hidden("""osascript -e 'tell application "System Events" to get name of every process whose background only is false'""", self.cancel)
            return {"apps": r["stdout"].strip()}
        return {"note": "install wmctrl to list windows"}

    def _focus_window(self, title):
        if sys.platform == "win32":
            ps = ("$w=New-Object -ComObject WScript.Shell; $ok=$w.AppActivate('%s'); $ok" % title.replace("'", "''"))
            return terminal.run_hidden(ps, self.cancel)
        if shutil.which("wmctrl"):
            return terminal.run_hidden("wmctrl -a " + json.dumps(title), self.cancel)
        if sys.platform == "darwin":
            return terminal.run_hidden("osascript -e 'tell application %s to activate'" % json.dumps(title), self.cancel)
        raise RuntimeError("install wmctrl to focus windows")

    def _open(self, target):
        if sys.platform == "win32":
            os.startfile(target)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sleep(1.5)
        return {"opened": target}

    # ---- terminals
    def _terminal_run(self, command, cwd=None, timeout=60, shell="auto", stdin=None):
        return terminal.run_hidden(command, self.cancel, cwd, min(max(timeout, 1), 3600), shell, stdin)

    def _terminal_open(self, command=None, cwd=None, keep_open=True):
        return terminal.open_visible(command, cwd, keep_open)

    def _session_start(self, command=None, cwd=None):
        return self.sessions.start(command, cwd)

    def _session_send(self, session, text, wait=1.0):
        return self.sessions.send(session, text, min(wait, 30))

    def _session_read(self, session):
        return self.sessions.read(session)

    def _session_close(self, session):
        return self.sessions.close(session)

    def _run_python(self, code, timeout=60):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(code)
        try:
            return terminal.run_hidden(subprocess.list2cmdline([sys.executable, "-I", f.name]) if sys.platform == "win32"
                                       else "%s -I %s" % (json.dumps(sys.executable), json.dumps(f.name)), self.cancel, timeout=timeout, shell="cmd" if sys.platform == "win32" else "auto")
        finally:
            os.unlink(f.name)

    # ---- files
    def _read_file(self, path, offset=0, limit=20000):
        data = Path(path).expanduser().read_bytes()
        text = terminal.decode(data)
        return {"size": len(data), "offset": offset, "content": text[offset:offset + limit]}

    def _write_file(self, path, content, append=False):
        p = Path(path).expanduser()
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a" if append else "w", encoding="utf-8", newline="") as f:
            f.write(content)
        return {"written": str(p), "chars": len(content)}

    def _list_dir(self, path):
        p = Path(path).expanduser()
        rows = []
        for e in sorted(p.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))[:300]:
            try:
                rows.append({"name": e.name + ("/" if e.is_dir() else ""), "size": e.stat().st_size if e.is_file() else None})
            except OSError:
                rows.append({"name": e.name, "error": "unreadable"})
        return {"path": str(p.resolve()), "entries": rows}

    def _delete_path(self, path):
        p = Path(path).expanduser()
        if p.resolve() in (Path(p.anchor), Path.home()):
            raise ValueError("Refusing to delete a filesystem root or the home folder")
        shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
        return {"deleted": str(p)}

    # ---- clipboard / system
    def _clipboard_get(self):
        return {"text": pyperclip.paste()[:20000]}

    def _clipboard_set(self, text):
        pyperclip.copy(text)
        return {"set": len(text)}

    def _list_processes(self, filter="", limit=60):
        rows = []
        for p in psutil.process_iter(["pid", "name", "username", "memory_info"]):
            n = p.info["name"] or ""
            if filter.lower() in n.lower():
                rows.append({"pid": p.info["pid"], "name": n, "user": p.info["username"],
                             "mb": round((p.info["memory_info"].rss if p.info["memory_info"] else 0) / 1048576)})
        return {"total": len(rows), "processes": rows[:limit]}

    def _kill_process(self, pid, force=False):
        if pid == os.getpid():
            raise ValueError("That is the agent itself")
        p = psutil.Process(pid)
        name = p.name()
        p.kill() if force else p.terminate()
        return {"signalled": pid, "name": name}

    def _system_info(self):
        vm = psutil.virtual_memory()
        return {"os": platform.platform(), "user": os.environ.get("USERNAME") or os.environ.get("USER"),
                "cwd": os.getcwd(), "home": str(Path.home()), "cpus": os.cpu_count(),
                "ram_gb": round(vm.total / 2**30, 1), "ram_free_gb": round(vm.available / 2**30, 1),
                "disks": [{"mount": d.mountpoint, "free_gb": round(psutil.disk_usage(d.mountpoint).free / 2**30, 1)}
                          for d in psutil.disk_partitions() if d.fstype][:8], "time": time.strftime("%Y-%m-%d %H:%M:%S")}

    def _wait(self, seconds):
        self.sleep(min(seconds, 120))
        return {"waited": seconds}

    def close(self):
        self.sessions.close_all()
