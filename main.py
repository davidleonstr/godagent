"""Compatibility shim: `python main.py` still starts the chat UI.

The application now lives in the importable package (see godagent/cli.py), so you can
also run `python -m godagent ...` or, after `pip install .`, just `godagent ...`.
"""
import sys

from godagent.cli import main

if __name__ == "__main__":
    sys.exit(main())
