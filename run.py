#!/usr/bin/env python3
"""Launcher for EZDELETE — installs dependencies on first launch, then starts the app."""
import importlib.util
import subprocess
import sys
from pathlib import Path

REQUIRED = ("PyQt6", "PIL", "pillow_heif", "send2trash")
PACKAGE_NAMES = {
    "PyQt6": "PyQt6",
    "PIL": "pillow",
    "pillow_heif": "pillow-heif",
    "send2trash": "send2trash",
}


def main():
    project_dir = Path(__file__).parent
    main_py = project_dir / "main.py"

    missing = [mod for mod in REQUIRED if importlib.util.find_spec(mod) is None]

    if missing:
        print("First launch — installing dependencies:", ", ".join(missing))
        print("(this only happens once)")
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", str(project_dir / "requirements.txt")],
            cwd=project_dir,
        )
        if result.returncode != 0:
            print("Could not install dependencies automatically.")
            print("Try running manually: pip install -r requirements.txt")
            input("Press Enter to close...")
            sys.exit(1)

    args = [sys.executable, str(main_py)] + sys.argv[1:]
    sys.exit(subprocess.run(args, cwd=project_dir).returncode)


if __name__ == "__main__":
    main()
