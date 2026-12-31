"""Exercise the actual embedded UI. All data is in the verifier's scratch directory."""

import os
from pathlib import Path


def exercise(page):
    page.set_default_timeout(12000)

    def label(name):
        return page.get_by_text(name, exact=True).first

    def click(name):
        label(name).click()
        page.wait_for_timeout(350)
        if page.locator('[data-testid="stException"]').count():
            raise AssertionError("Desktop script failed")

    def snapshot(name):
        if os.environ.get("DATASCOPE_SCREENSHOTS"):
            page.wait_for_timeout(650)
            page.screenshot(
                path=str(Path(os.environ["DATASCOPE_SCREENSHOTS"]) / f"{name}.png")
            )

    try:
        page.set_viewport_size({"width": 1480, "height": 995})
        snapshot("overview")
        page.get_by_role("button", name="Inspect duplicate rows").click()
        page.get_by_text("80 of 12,480 rows", exact=False).first.wait_for()
        with page.expect_download() as downloaded:
            click("Export filtered CSV")
        assert len(downloaded.value.path().read_bytes().splitlines()) == 81
        canvas = page.locator('[data-testid="stDataFrame"] canvas').first
        canvas.scroll_into_view_if_needed()
        bounds = canvas.bounding_box()
        page.mouse.click(bounds["x"] + 17, bounds["y"] + 54)
        with page.expect_download() as downloaded:
            click("Export selected (1)")
        assert len(downloaded.value.path().read_bytes().splitlines()) == 2
        click("Saved views")
        page.get_by_label("View name").fill("Repeats")
        click("Save view")
        page.keyboard.press("Escape")
        click("Clear view")
        page.get_by_text("12,480 of 12,480 rows", exact=False).first.wait_for()
        click("Saved views")
        click("Apply view")
        page.keyboard.press("Escape")
        page.get_by_text("80 of 12,480 rows", exact=False).first.wait_for()
        page.keyboard.press("Control+k")
        page.get_by_text("Find a command or page", exact=True).first.wait_for()
        page.keyboard.press("Escape")
        click("Data Cleaning")
        click("Data Explorer")
        page.get_by_text("80 of 12,480 rows", exact=False).first.wait_for()
        click("Settings")
        page.locator("[data-testid=stSelectbox]").filter(
            has_text="Appearance"
        ).first.click()
        page.get_by_role("option", name="Light", exact=True).click()
        click("Save preferences")
        page.locator('.crumb[data-theme="Light"]').wait_for()
        click("Overview")
        label("Dataset preview").wait_for()
        page.wait_for_timeout(3800)
        snapshot("light")
        assert (
            page.locator("[data-testid=stApp]").evaluate(
                "x=>getComputedStyle(x).backgroundColor"
            )
            == "rgb(245, 247, 251)"
        )
        page.set_viewport_size({"width": 1000, "height": 720})
        snapshot("laptop")
        page.set_viewport_size({"width": 1480, "height": 995})
        click("Visualizations")
        label("Save chart").wait_for()
        snapshot("charts")
        click("Save chart")
        click("Saved charts · 1")
        label("Chart name").wait_for()
        click("Dashboard Builder")
        click("New dashboard")
        click("Create")
        click("Add widget")
        page.get_by_text("Add widget", exact=True).last.click()
        label("Edit widget").wait_for()
        page.keyboard.press("Escape")
        click("Overview")
        label("Dataset preview").wait_for()
        page.keyboard.press("Control+o")
        label("Import a dataset").wait_for()
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        page.set_default_timeout(60000)
    except Exception:
        print(
            page.locator("body").inner_text()[:1800].encode("ascii", "replace"),
            flush=True,
        )
        snapshot("failed")
        raise


def check_history(page):
    def click(text):
        page.get_by_text(text, exact=True).first.click(timeout=10000)
        page.wait_for_timeout(400)

    page.keyboard.press("Control+s")
    page.locator('.crumb[data-saves="2"]').wait_for(timeout=10000)
    click("Project History")
    click("Transfer a project")
    click("Prepare portable copy")
    with page.expect_download() as downloaded:
        click("Download project")
    data = downloaded.value.path().read_bytes()
    assert data.startswith(b"PK")
    click("Recovery snapshots")
    click("Restore as a copy")
    page.get_by_text("restored v1", exact=False).first.wait_for(timeout=10000)
    click("Project History")
    click("Transfer a project")
    page.locator("input[type=file]").first.set_input_files(
        dict(name="copy.datascope", mimeType="application/octet-stream", buffer=data)
    )
    click("Open as a new project")
    click("Discard and continue")
    page.get_by_text("Dataset preview", exact=True).first.wait_for(timeout=10000)
    assert page.locator('.crumb[data-project-state="unsaved"]').count()
    click("Project History")
    click("Open")
    click("Discard and continue")
    page.locator('.crumb[data-project-state="clean"]').wait_for(timeout=10000)
    print("Verified portable transfer and snapshot recovery.", flush=True)


def verify_close_prompt(page, proc, home):
    """Drive the WinForms prompt only in the temporary verifier process."""
    import ctypes as ct
    import sqlite3
    import time
    from ctypes import wintypes

    api = ct.windll.user32
    callback = ct.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    api.GetWindow.restype = wintypes.HWND

    def windows(parent=None):
        items = []

        @callback
        def add(hwnd, unused):
            pid = wintypes.DWORD()
            api.GetWindowThreadProcessId(hwnd, ct.byref(pid))
            if pid.value == proc.pid and api.IsWindowVisible(hwnd):
                buf = ct.create_unicode_buffer(200)
                api.GetClassNameW(hwnd, buf, 200)
                kind = buf.value
                api.SendMessageW(hwnd, 13, 200, buf)
                items.append((hwnd, kind, buf.value))
            return True

        if parent:
            api.EnumChildWindows(parent, add, 0)
        else:
            api.EnumWindows(add, 0)
        return items

    def close(action):
        main = next(h for h, k, t in windows() if t == "DataScope")
        api.PostMessageW(main, 0x112, 0xF060, 0)
        for _ in range(40):
            time.sleep(0.15)
            visible = windows()
            for hwnd, _, _ in visible:
                if hwnd == main:
                    continue
                for child, kind, text in windows(hwnd):
                    if "BUTTON" in kind.upper() and text == action:
                        api.PostMessageW(child, 0xF5, 0, 0)
                        return
        print((home / "launcher.log").read_text())
        raise AssertionError(
            (proc.poll(), visible, [windows(h) for h, k, t in visible if h != main])
        )

    page.get_by_text("Project History", exact=True).first.click()
    page.get_by_text("New project", exact=True).first.click()
    page.get_by_text("Untitled project", exact=False).first.wait_for()
    page.get_by_text("Import data", exact=True).first.click()
    page.get_by_text("Add sample orders", exact=True).first.click()
    page.locator('.crumb[data-project-state="unsaved"]').wait_for()
    page.wait_for_timeout(900)
    close("Cancel")
    page.wait_for_timeout(500)
    assert proc.poll() is None
    close("Save")
    page.get_by_text("Save as new project", exact=True).first.click(timeout=10000)
    proc.wait(timeout=20)
    db = sqlite3.connect(home / "library.sqlite3")
    try:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM projects WHERE name='Untitled project'"
            ).fetchone()[0]
            == 1
        )
    finally:
        db.close()
    assert (home / "window.txt").is_file()
    print("Verified Cancel and Save on close, and stored window placement.", flush=True)
