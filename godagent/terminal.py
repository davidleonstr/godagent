"""Hidden shell commands, persistent hidden sessions, and visible terminal windows."""
import os
import shutil
import subprocess
import sys
import threading
import time

WIN = sys.platform == "win32"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if WIN else 0

def clip(text, limit=12000):
    return text if len(text) <= limit else text[:limit // 2] + "\n...[%d chars cut]...\n" % (len(text) - limit) + text[-limit // 2:]

def decode(b):
    for enc in ("utf-8", "cp850" if WIN else "latin-1"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", "replace")

def run_hidden(command, cancel, cwd=None, timeout=60, shell="auto", stdin_text=None):
    """Run a command with no window. shell: auto | powershell | cmd | bash | python-style argv not supported."""
    if WIN and shell in ("auto", "powershell"):
        argv = ["powershell", "-NoProfile", "-NonInteractive", "-Command", command]
        use_shell = False
    elif shell == "bash" or (not WIN and shell == "auto"):
        argv, use_shell = command, True
    else:
        argv, use_shell = command, True
    p = subprocess.Popen(argv, shell=use_shell, cwd=cwd or None, stdin=subprocess.PIPE if stdin_text else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
    out, err, end = [b"", b""], None, time.monotonic() + timeout
    box = {}
    t = threading.Thread(target=lambda: box.update(r=p.communicate(stdin_text.encode() if stdin_text else None)), daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.1)
        if cancel.is_set() or time.monotonic() > end:
            p.kill()
            t.join(2)
            return {"exit_code": None, "timed_out": not cancel.is_set(), "stopped": cancel.is_set(),
                    "stdout": clip(decode(box["r"][0])) if "r" in box else "", "stderr": clip(decode(box["r"][1])) if "r" in box else ""}
    return {"exit_code": p.returncode, "stdout": clip(decode(box["r"][0])), "stderr": clip(decode(box["r"][1]))}

def open_visible(command=None, cwd=None, keep_open=True):
    """Open a real terminal window the user can watch, optionally running a command."""
    cwd = cwd or os.path.expanduser("~")
    if WIN:
        flag = "/k" if keep_open else "/c"
        subprocess.Popen(["cmd", flag, command] if command else ["cmd"], cwd=cwd, creationflags=subprocess.CREATE_NEW_CONSOLE)
        return {"opened": "cmd"}
    if sys.platform == "darwin":
        script = 'tell application "Terminal" to do script "cd %s%s"\ntell application "Terminal" to activate' % (
            cwd.replace('"', '\\"'), ("; " + command.replace('\\', '\\\\').replace('"', '\\"')) if command else "")
        subprocess.Popen(["osascript", "-e", script], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"opened": "Terminal.app"}
    tail = "; exec bash" if keep_open else ""
    inner = (command or "") + tail if command else "exec bash"
    for exe, pre in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]),
                     ("xfce4-terminal", ["-x"]), ("alacritty", ["-e"]), ("kitty", []), ("xterm", ["-e"])):
        if shutil.which(exe):
            subprocess.Popen([exe] + pre + ["bash", "-lc", inner], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)     # detached: outlives the agent
            return {"opened": exe}
    raise RuntimeError("no terminal emulator found")

class Sessions:
    """Persistent hidden shells: start, send input, read new output."""

    def __init__(self):
        self.procs = {}
        self.n = 0

    def start(self, command=None, cwd=None):
        argv = command or (["powershell", "-NoProfile", "-NoLogo", "-Command", "-"] if WIN else ["bash"])
        p = subprocess.Popen(argv, shell=isinstance(argv, str), cwd=cwd or None, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        self.n += 1
        sid = "s%d" % self.n
        buf = {"p": p, "data": bytearray(), "lock": threading.Lock()}

        def pump():
            for chunk in iter(lambda: p.stdout.read1(4096), b""):
                with buf["lock"]:
                    buf["data"] += chunk
        threading.Thread(target=pump, daemon=True).start()
        self.procs[sid] = buf
        return {"session": sid, "pid": p.pid}

    def _get(self, sid):
        if sid not in self.procs:
            raise ValueError("unknown session %r (have %s)" % (sid, list(self.procs)))
        return self.procs[sid]

    def send(self, sid, text, wait=1.0):
        b = self._get(sid)
        b["p"].stdin.write((text + "\n").encode())
        b["p"].stdin.flush()
        time.sleep(wait)
        return self.read(sid)

    def read(self, sid):
        b = self._get(sid)
        with b["lock"]:
            data, b["data"] = bytes(b["data"]), bytearray()
        return {"output": clip(decode(data)), "running": b["p"].poll() is None, "exit_code": b["p"].poll()}

    def close(self, sid):
        b = self._get(sid)
        b["p"].kill()
        del self.procs[sid]
        return {"closed": sid}

    def close_all(self):
        for sid in list(self.procs):
            try:
                self.close(sid)
            except Exception:
                pass
