"""Packaging for godagent - an LLM agent that operates this computer.

    pip install .            # add --no-deps if the deps are already installed
    pip install -e .         # editable, for hacking on the code
    pip install .[full]      # + rich markdown UI and the pynput kill switch
    godagent --help
    python -m godagent --help

Runtime dependencies are declared here (not read from requirements.txt, which is a
`pip freeze` of the author's whole venv and far too heavy for a library).
"""
import re
from pathlib import Path

from setuptools import find_packages, setup

ROOT = Path(__file__).parent

def read(*parts, encoding="utf-8"):
    """Read a text file from the project root, tolerating a missing file / odd encoding."""
    path = ROOT.joinpath(*parts)
    if not path.exists():
        return ""
    return path.read_text(encoding=encoding, errors="replace")

def version():
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', read("godagent", "__init__.py"), re.M)
    if not match:
        raise SystemExit("setup.py: could not find __version__ in godagent/__init__.py")
    return match.group(1)

INSTALL_REQUIRES = [
    "openai>=1.40",        # llm.py: Responses / Chat Completions clients
    "mss>=9.0",            # screen.py: fast screen capture
    "pillow>=10.0",        # screen.py: scaling and PNG encoding of screenshots
    "pyautogui>=0.9.54",   # mouse, keyboard, corner fail-safe
    "PyGetWindow>=0.0.9",  # list_windows / focus_window
    "psutil>=5.9",         # system_info / list_processes
    "pyperclip>=1.8",      # clipboard_get / clipboard_set
]

EXTRAS_REQUIRE = {
    "rich": ["rich>=13.0"],        # markdown chat UI (ui.py falls back to plain ANSI)
    "hotkey": ["pynput>=1.7"],     # global Ctrl+Alt+Shift+Q kill switch (safety.py)
}
EXTRAS_REQUIRE["full"] = INSTALL_REQUIRES + EXTRAS_REQUIRE["rich"] + EXTRAS_REQUIRE["hotkey"]
EXTRAS_REQUIRE["dev"] = ["build>=1.0", "wheel", "twine", "pytest>=7"]

setup(
    name="godagent",
    version=version(),
    description="An LLM agent that operates this computer: sees the screen, moves the mouse, types, runs commands.",
    long_description=read("README.md"),
    long_description_content_type="text/markdown",
    author="David",
    python_requires=">=3.9",
    packages=find_packages(include=["godagent", "godagent.*"]),
    include_package_data=True,
    install_requires=INSTALL_REQUIRES,
    extras_require=EXTRAS_REQUIRE,
    entry_points={"console_scripts": ["godagent=godagent.cli:main"]},
    keywords=["llm", "agent", "automation", "computer-use", "screen-control", "pyautogui", "openai"],
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Environment :: Console",
        "Intended Audience :: Developers",
        "Natural Language :: English",
        "Operating System :: Microsoft :: Windows",
        "Operating System :: MacOS",
        "Operating System :: POSIX :: Linux",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3 :: Only",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: System :: Systems Administration",
        "Topic :: Utilities",
    ],
    zip_safe=False,
)
