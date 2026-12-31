# Building DataScope for Windows

Build on Windows 11 x64 with Python 3.12, pip and the Windows .NET Framework 4.x C# compiler. The desktop host uses Windows Forms and the Microsoft Edge WebView2 Runtime. No .NET SDK, system Python or network access is required on a user's machine. Install the [WebView2 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) if it is missing.

From the repository root in an activated build environment, run the following commands.

```powershell
python -m pip install -r requirements.txt playwright
python -m pytest -q
python windows/build.py
python windows/verify.py
```

The build downloads the [CPython embeddable distribution](https://www.python.org/downloads/windows/) and a [portable Inno Setup compiler](https://jrsoftware.org/inno-setup/downloads) into the ignored build directory. It also obtains the Microsoft WebView2 SDK from NuGet and ships its WinForms and Core assemblies, x64 loader, license and notices. It checks all three SHA-256 digests and installs the pinned, hash-checked x64 wheels from `runtime.txt` into a temporary staging folder. Keep the wheel lock aligned with the target Python minor version. The embedded interpreter is isolated by its `._pth` file. No virtual environment, secrets, project library or development tools ship in the package.

The outputs in `dist` are an unsigned per-user setup executable, a portable ZIP and a checksum manifest. The installer targets the current user's Programs directory and provides a Start menu shortcut, optional desktop shortcut and uninstaller. Both editions use the same local project library.

## Verification

Run the full verification on a clean Windows machine with no installed or running packaged copy. It extracts the ZIP, installs and uninstalls the setup in a temporary directory, and launches both copies with a temporary library and a restricted PATH. The verifier starts DataScope.exe normally and attaches Playwright to the [embedded WebView2 control](https://playwright.dev/python/docs/webview2). The test process requests an ephemeral debugging port for its disposable WebView2 profile. Normal app launches do not enable this. The test confirms single-instance behavior, imports records, saves, downloads a PDF, reloads and closes the window. It verifies that the local port shuts down and that the project database survives uninstall. The release workflow checks for WebView2 on the temporary Windows runner and installs the Microsoft-signed runtime there if needed.

Set `DATASCOPE_EXTENDED_TEST=1` for direct verification of saved views, transfer, recovery, shortcuts and appearance. To capture the desktop content, set `DATASCOPE_SCREENSHOTS` to an output folder as well. On hosted Windows runners, `DATASCOPE_TEST_CLIENT=native` checks the native window, its WebView2 process and successful UI startup without enabling debugging. Both modes assert that unauthenticated requests are denied, that closing stops the service and that uninstall preserves the library.

## Publishing

If a release fails in the test harness, fix the checks on main and run **Windows release** manually with the existing tag. The workflow compares the source with the tag and allows changes only to this build guide, the release workflow and the verifier. Changes to the shipped app need a new version.

Review the release notes, version in `build.py`, assembly version and download links before creating a matching version tag. The Windows release workflow runs on a pushed tag in the form `v1.2.0`. It builds with read-only repository access. A separate publisher verifies the checksums and creates the GitHub release from the tested files. The hosted build can differ byte-for-byte from a local build. Compare downloads against the checksums attached to that specific release.
