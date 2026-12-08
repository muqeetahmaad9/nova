"""Start Nova: python main.py   (or double-click Start Nova.bat)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nova.app import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run())
