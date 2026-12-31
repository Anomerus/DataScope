"""Test the released executables on Windows with no Python on the app's PATH."""

import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import urlopen
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

from build import DIST, PREFIX, sha


def desktop_server(home, proc):
    # Before creating any other client, require a real desktop session to have
    # opened the project library. Starting the HTTP server alone cannot do this.
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline and proc.poll() is None:
        if (home / "launcher.log").exists() and "Desktop ready" in (
            home / "launcher.log"
        ).read_text(errors="ignore"):
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("The desktop session never initialized the library.")
    script = f"""
        $ErrorActionPreference = 'Stop'
        $app = Get-Process -Id {proc.pid}
        if (!$app.MainWindowHandle.ToInt64() -or $app.MainWindowTitle -ne 'DataScope') {{
            throw 'The DataScope window was not found.'
        }}
        $children = Get-CimInstance Win32_Process -Filter 'ParentProcessId={proc.pid}'
        if ('msedgewebview2.exe' -notin $children.Name) {{ throw 'Missing WebView2' }}
        ($children | Where-Object Name -eq 'python.exe').CommandLine
    """
    command = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        text=True,
        timeout=30,
    )
    match = re.search(r"serve\.py (\d+)\s*$", command)
    if not match:
        raise RuntimeError("Cannot identify the desktop server port.")
    print("Verified DataScope window, WebView2 and desktop session.", flush=True)
    return f"http://127.0.0.1:{match[1]}/"


def check_isolation(address):
    for path in ("/", "/_stcore/health", "/_stcore/stream", "/media/test"):
        try:
            with urlopen(f"http://127.0.0.1:{address.port}{path}", timeout=5):
                raise AssertionError(
                    "Desktop endpoint accepted a request without a session"
                )
        except HTTPError as exc:
            assert exc.code == 403
    print("Verified that external clients cannot open the workspace.", flush=True)


def workspace_page(pw, home, proc, endpoint):
    wait_for_view(home, proc, endpoint)
    browser = pw.chromium.connect_over_cdp(endpoint, artifacts_dir=home / "downloads")
    context = browser.contexts[0]
    return context.pages[0] if context.pages else context.wait_for_event("page")


def wait_for_view(home, proc, endpoint):
    # Some WebView2 runtimes do not write DevToolsActivePort in the profile.
    deadline = time.monotonic() + 80
    while time.monotonic() < deadline and proc.poll() is None:
        try:
            with urlopen(endpoint + "/json/version", timeout=1) as response:
                if b"webSocketDebuggerUrl" in response.read():
                    return
        except OSError:
            pass
        time.sleep(0.2)
    raise RuntimeError(
        f"Could not attach to WebView2. Exit code: {proc.poll()}. "
        f"Profile entries: {list(home.glob('WebView2/EBWebView/*'))}"
    )


def close_window(proc):
    if proc.poll() is None:
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                f"(Get-Process -Id {proc.pid}).CloseMainWindow() | Out-Null",
            ],
            timeout=10,
        )
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=10)
            raise


def verify_app(root, home):
    home = home.resolve()
    executable = root / "DataScope.exe"
    env = dict(
        os.environ,
        PATH=str(Path(os.environ["SystemRoot"]) / "System32"),
        DATASCOPE_HOME=str(home),
    )
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(key, None)
    print("Launching", executable, flush=True)
    endpoint = None
    if os.environ.get("DATASCOPE_TEST_CLIENT") != "native":
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        endpoint = f"http://127.0.0.1:{port}"
        env["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (
            f"--remote-debugging-port={port} --disable-gpu"
        )
    with subprocess.Popen([executable], cwd=home, env=env) as proc:
        try:
            if endpoint is None:
                address = urlparse(desktop_server(home, proc))
            else:
                with sync_playwright() as pw:
                    page = workspace_page(pw, home, proc, endpoint)
                    page.set_default_timeout(60000)
                    page.on("pageerror", lambda e: print(e))
                    page.on(
                        "response",
                        lambda r: print(r.status, r.url) if r.status >= 400 else None,
                    )
                    page.wait_for_url("http://127.0.0.1:*/**")
                    address = urlparse(page.url)
                    assert address.hostname == "127.0.0.1" and address.port
                    print("Connected to the packaged workspace.", flush=True)

                    def label(text):
                        return page.get_by_text(text, exact=True).first

                    label("Dataset preview").wait_for()
                    page.locator('.crumb[data-project-state="clean"]').wait_for()
                    assert (
                        subprocess.run(
                            [executable], cwd=home, env=env, timeout=10
                        ).returncode
                        == 0
                    )
                    assert len(page.context.pages) == 1 and proc.poll() is None
                    if os.environ.get("DATASCOPE_EXTENDED_TEST"):
                        from desktop_checks import exercise

                        exercise(page)
                    label("Visualizations").click()
                    label("Save chart").wait_for()
                    label("Import data").click()
                    page.locator("input[type=file]").first.set_input_files(
                        Path(__file__).resolve().parents[1]
                        / "sample_data/contacts.json"
                    )
                    label("Import dataset").click()
                    label("Imported contacts.json · 3 rows").wait_for()
                    page.locator('.crumb[data-project-state="unsaved"]').wait_for()
                    label("Save").click()
                    label("Save as new project").click()
                    page.get_by_text("Saved locally", exact=False).first.wait_for()
                    if os.environ.get("DATASCOPE_EXTENDED_TEST"):
                        from desktop_checks import check_history

                        check_history(page)
                    label("Reports").click()
                    label("Generate export").click()
                    with page.expect_download() as downloaded:
                        label("Download PDF").click()
                    assert downloaded.value.path().read_bytes().startswith(b"%PDF")
                    page.reload()
                    label("Imported contacts.json · 3 rows").wait_for()
                    assert not page.locator('[data-testid="stException"]').count()
                    page.locator('.crumb[data-project-state="clean"]').wait_for()
                    print(
                        "Verified the desktop workspace and saved project.", flush=True
                    )
                    check_isolation(address)
                    if os.environ.get("DATASCOPE_EXTENDED_TEST"):
                        from desktop_checks import verify_close_prompt

                        verify_close_prompt(page, proc, home)
            if endpoint is None:
                check_isolation(address)
        except Exception:
            log = home / "launcher.log"
            if (home / "diagnostics.log").exists():
                print((home / "diagnostics.log").read_text())
            if log.exists():
                print(log.read_text(encoding="utf-8", errors="replace")[-4000:])
            raise
        finally:
            close_window(proc)
        assert proc.returncode == 0
        with socket.socket() as sock:
            sock.settimeout(2)
            assert sock.connect_ex(("127.0.0.1", address.port)) != 0
        assert (home / "library.sqlite3").is_file()
    for _ in range(50):
        if not (home / "WebView2/EBWebView/lockfile").exists():
            break
        time.sleep(0.1)
    print("Verified desktop launch and shutdown.", flush=True)


def check_installer(temp):
    import winreg

    existing = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{80E6FB33-A80D-4CED-8817-20E74E8AB682}_is1"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, existing):
            raise RuntimeError(
                "Run installer verification on a machine without an existing DataScope installation."
            )
    except FileNotFoundError:
        pass
    folder = temp / "Installed DataScope"
    flags = ["/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES", "/SP-"]
    setup = DIST / (PREFIX + "-Setup.exe")
    subprocess.run(
        [setup, *flags, "/NOICONS", "/TASKS=", f"/DIR={folder}"],
        check=True,
        timeout=240,
    )
    try:
        verify_app(folder, temp)
    finally:
        subprocess.run([folder / "unins000.exe", *flags], check=True, timeout=240)
    for _ in range(25):
        if not (folder / "DataScope.exe").exists():
            break
        time.sleep(0.2)
    assert not (folder / "DataScope.exe").exists()
    assert (temp / "library.sqlite3").exists()
    print("Verified uninstall and library retention.", flush=True)


def main():
    if len(sys.argv) > 1:
        with TemporaryDirectory() as tmp:
            verify_app(Path(sys.argv[1]).resolve(), Path(tmp))
        return
    for line in (DIST / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split("  ", 1)
        assert sha(DIST / name) == digest
    with TemporaryDirectory() as tmp:
        with ZipFile(DIST / (PREFIX + "-Portable.zip")) as archive:
            archive.extractall(tmp)
        verify_app(Path(tmp) / "DataScope", Path(tmp))
    with TemporaryDirectory() as tmp:
        check_installer(Path(tmp))


if __name__ == "__main__":
    main()
