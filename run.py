"""Entry script: `python run.py` from the project folder, and PyInstaller entry point."""
import os
import sys

_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
if os.path.isdir(_SRC) and _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from iped_launcher.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
