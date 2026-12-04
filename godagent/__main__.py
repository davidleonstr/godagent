"""`python -m godagent` starts the same chat UI as the `godagent` console script."""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
