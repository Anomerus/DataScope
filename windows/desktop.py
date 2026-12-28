"""Compile the desktop shell on demand when running a source checkout."""

import os
import sys

from build import BUILD, WIN, build_launcher


def main():
    directory = BUILD / "desktop"
    directory.mkdir(parents=True, exist_ok=True)
    exe = directory / "DataScope.exe"
    inputs = [
        WIN / name
        for name in ("Launcher.cs", "build.py", "icon.py", "desktop.manifest")
    ]
    if not exe.exists() or any(p.stat().st_mtime > exe.stat().st_mtime for p in inputs):
        build_launcher(directory, sys.executable, source=True)
    os.startfile(exe)


if __name__ == "__main__":
    main()
