"""Test the released executables on Windows with no Python on the app's PATH."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

from build import DIST, PREFIX, sha


def verify_app(root, home):
    executable = root / "DataScope.exe"
    env = dict(
        os.environ,
        PATH=str(Path(os.environ["SystemRoot"]) / "System32"),
        DATASCOPE_HOME=str(home),
    )
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(key, None)
    print("Launching", executable, flush=True)
    with subprocess.Popen(
        [executable, "--headless"],
        cwd=home,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as proc:
        try:
            url = proc.stdout.readline().strip()
            address = urlparse(url)
            assert address.hostname == "127.0.0.1" and address.port, url
            assert (
                subprocess.run(
                    [executable, "--headless"],
                    cwd=home,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    timeout=10,
                ).returncode
                == 2
            )
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page(viewport={"width": 1480, "height": 995})
                page.route(
                    "**/*",
                    lambda route: (
                        route.continue_()
                        if route.request.url.startswith(url)
                        else route.abort()
                    ),
                )
                page.set_default_timeout(60000)
                page.on("pageerror", lambda e: print(e))
                page.on(
                    "response",
                    lambda r: print(r.status, r.url) if r.status >= 400 else None,
                )
                page.goto(url)

                def label(text):
                    return page.get_by_text(text, exact=True).first

                label("Dataset preview").wait_for()
                label("Visualizations").click()
                label("Save chart").wait_for()
                label("Import data").click()
                page.locator("input[type=file]").first.set_input_files(
                    root / "app/sample_data/contacts.json"
                )
                label("Import dataset").click()
                label("Imported contacts.json · 3 rows").wait_for()
                label("Save").click()
                label("Save as new project").click()
                page.get_by_text("Saved locally", exact=False).first.wait_for()
                label("Reports").click()
                label("Generate export").click()
                with page.expect_download() as downloaded:
                    label("Download PDF").click()
                assert downloaded.value.path().read_bytes().startswith(b"%PDF")
                page.reload()
                label("Imported contacts.json · 3 rows").wait_for()
                assert not page.locator('[data-testid="stException"]').count()
                browser.close()
        except Exception:
            log = home / "launcher.log"
            if (home / "diagnostics.log").exists():
                print((home / "diagnostics.log").read_text())
            if log.exists():
                print(log.read_text(encoding="utf-8", errors="replace")[-4000:])
            raise
        finally:
            proc.stdin.close()
            proc.wait(timeout=20)
        assert proc.returncode == 0
        with socket.socket() as sock:
            sock.settimeout(2)
            assert sock.connect_ex(("127.0.0.1", address.port)) != 0
        assert (home / "library.sqlite3").is_file()
    print(
        "Verified launch, charts, import, save, PDF, reload and shutdown.", flush=True
    )


def check_installer(temp):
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
