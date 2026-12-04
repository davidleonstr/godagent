"""Clear the terminal screen (Windows or POSIX), including the scrollback."""
import os
import sys

def clear():
    os.system("cls" if os.name == "nt" else "clear")
    sys.stdout.write("\033[3J")
    sys.stdout.flush()
