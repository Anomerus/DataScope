"""Reproduce the README images in a disposable, offline test workspace."""

import os
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


def run():
    with TemporaryDirectory() as home, sync_playwright() as pw:
        port = 18647
        url = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                f"--server.port={port}",
            ],
            env=dict(os.environ, DATASCOPE_HOME=home),
            stdout=subprocess.DEVNULL,
        )
        try:
            for _ in range(50):
                try:
                    with urlopen(url + "/_stcore/health", timeout=1):
                        break
                except OSError:
                    time.sleep(0.2)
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
            page.set_default_timeout(12000)
            page.goto(url)
            page.get_by_text("Dataset preview", exact=True).first.wait_for()
            page.wait_for_timeout(1200)

            page.screenshot(path="docs/overview.png")
            page.get_by_text("Visualizations", exact=True).first.click()
            page.mouse.move(1400, 950)
            page.get_by_text("Save chart", exact=True).first.wait_for()
            page.wait_for_timeout(1200)
            page.screenshot(path="docs/charts.png")

            def click(label):
                page.get_by_text(label, exact=True).first.click()
                page.wait_for_timeout(500)
                if page.locator('[data-testid="stException"]').count():
                    raise RuntimeError(
                        page.locator('[data-testid="stException"]').first.inner_text()
                    )

            try:
                click("Save chart")
                click("Saved charts · 1")
                page.get_by_text("Chart name", exact=True).first.wait_for()
                click("Dashboard Builder")
                click("New dashboard")
                click("Create")
                click("Add widget")
                page.get_by_text("Add widget", exact=True).last.click()
                page.get_by_text("Edit widget", exact=True).first.wait_for()
                click("Import data")
                page.locator("input[type=file]").first.set_input_files(
                    "sample_data/contacts.json"
                )
                click("Import dataset")
                page.get_by_text(
                    "Imported contacts.json · 3 rows", exact=True
                ).first.wait_for()
                click("Data Cleaning")
                page.locator('[data-testid="stSelectbox"]').filter(
                    has_text="Task"
                ).first.click()
                click("Duplicates")
                click("Preview changes")
                click("Confirm and apply")
                click("Undo")
                click("Redo")
                click("Save")
                click("Save as new project")
                page.get_by_text("Saved locally", exact=False).first.wait_for()
                click("Reports")
                click("HTML")
                click("Generate export")
                with page.expect_download() as downloaded:
                    click("Download HTML")
                assert downloaded.value.path().stat().st_size > 500
                page.reload()
                page.get_by_text(
                    "Imported contacts.json · 3 rows", exact=True
                ).first.wait_for()
                page.get_by_text("Dataset preview", exact=True).first.wait_for()
                assert page.get_by_text("First 2 rows", exact=False).count() == 1
                click("Project History")
                click("Duplicate project")
                page.get_by_text(
                    "Retail analytics · Sample copy", exact=True
                ).first.wait_for()
                click("New project")
                page.get_by_text("Untitled project", exact=False).first.wait_for()
                click("Project History")
                click("Open")
                page.get_by_text("Dataset preview", exact=True).first.wait_for()
                print(
                    "Verified chart, dashboard, import, deduplication, undo, redo, save, report download and reload."
                )
            except Exception:
                print(
                    page.locator("body").inner_text()[:2500].encode("ascii", "replace")
                )
                raise
            finally:
                browser.close()
        finally:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    run()
