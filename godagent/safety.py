"""Kill switch, approval prompts and the audit log."""
import json
import time

READ_ONLY = {"screenshot", "screen_info", "list_windows", "list_dir", "read_file", "clipboard_get", "wait",
             "system_info", "list_processes", "session_read", "mouse_position"}

class Safety:
    def __init__(self, mode, log_path, cancel):
        self.mode, self.cancel = mode, cancel          # mode: "ask" or "god"
        self.always = set()
        self.log = open(log_path, "a", encoding="utf-8", buffering=1)
        self.hotkey = None

    def start_kill_switch(self, combo="<ctrl>+<alt>+<shift>+q"):
        """Global hotkey that stops the agent immediately. Moving the mouse into a screen corner also aborts (pyautogui)."""
        try:
            from pynput import keyboard
            self.hotkey = keyboard.GlobalHotKeys({combo: self.cancel.set})
            self.hotkey.daemon = True
            self.hotkey.start()
            return True
        except Exception:
            return False

    def audit(self, kind, **data):
        self.log.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, **data}, ensure_ascii=False, default=str) + "\n")

    def allow(self, name, args):
        if self.mode == "god" or name in READ_ONLY or name in self.always:
            return True
        text = json.dumps(args, ensure_ascii=False)[:600]
        while True:
            a = input("\n  ALLOW  %s %s\n  [y]es / [n]o / [a]lways for %s : " % (name, text, name)).strip().lower()
            if a in ("y", "yes"):
                return True
            if a in ("n", "no", ""):
                return False
            if a in ("a", "always"):
                self.always.add(name)
                return True
