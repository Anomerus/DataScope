# Building DataScope for Windows

Build on Windows 11 x64 with Python 3.12, pip and the Windows .NET Framework 4.x C# compiler. The launcher uses Windows Forms. No .NET SDK, system Python or network access is required on a user's machine. The automated browser verification uses Google Chrome.

From the repository root in an activated build environment, run the following commands.

```powershell
python -m pip install -r requirements.txt playwright
python -m pytest -q
python windows/build.py
python windows/verify.py
```

The build downloads the [CPython embeddable distribution](https://www.python.org/downloads/windows/) and a [portable Inno Setup compiler](https://jrsoftware.org/inno-setup/downloads) into the ignored build directory. It checks both SHA-256 digests and installs the pinned, hash-checked x64 wheels from `runtime.txt` into a temporary staging folder. Keep the wheel lock aligned with the target Python minor version. The embedded interpreter is isolated by its `._pth` file. No virtual environment, secrets, project library or development tools ship in the package.

The outputs in `dist` are an unsigned per-user setup executable, a portable ZIP and a checksum manifest. The installer targets the current user's Programs directory and provides a Start menu shortcut, optional desktop shortcut and uninstaller. Both editions use the same local project library.

## Verification

Run the full verification on a clean Windows machine with no installed or running packaged copy. It extracts the ZIP, installs and uninstalls the setup in a temporary directory, and launches both copies with a temporary library and a restricted PATH. It uses the EXE's `--headless` mode to print its loopback URL and wait for standard input. The test drives the packaged interface in Chrome, checks single-instance behavior, imports records, saves, downloads a PDF, reloads and verifies shutdown. The project database must survive uninstall. The interactive launcher and OS browser association can also be checked by opening DataScope.exe normally.

## Publishing

Review the release notes, version in `build.py`, assembly version and download links before creating a matching version tag. The Windows release workflow runs on a pushed tag in the form `v1.0.0`. It builds with read-only repository access. A separate publisher verifies the checksums and creates the GitHub release from the tested files. The hosted build can differ byte-for-byte from a local build. Compare downloads against the checksums attached to that specific release.
