import json
from io import BytesIO

import pandas as pd
from openpyxl import load_workbook

from core.dataset_manager import Dataset, Project
from export.render import excel, html_report, metadata, pdf
from export.report import SECTIONS, blocks
from export.tabular import csv_bytes


def test_reports():
    p = Project("A & B")
    d = Dataset(
        "a", pd.DataFrame({"n": [1.0, 2.0, None], "note": ["=1+1", "a", "<script>"]}), 1
    )
    p.add(d)
    items = blocks(p, d, SECTIONS) + [("Rows", d.frame)]
    assert b"<script>" not in html_report("<script>", items)
    assert pdf("Data", items).startswith(b"%PDF")
    book = load_workbook(BytesIO(excel("Data", items, d.frame)))
    assert book["Working data"]["B2"].value == "'=1+1"
    assert b"'=1+1" in csv_bytes(d.frame)
    assert json.loads(metadata("Data", items, {}))["sections"]


def test_chart_reports():
    import shutil
    from pathlib import Path

    import plotly.express as px
    import pytest

    if not (
        shutil.which("chromium")
        or shutil.which("google-chrome")
        or Path("C:/Program Files/Google/Chrome/Application/chrome.exe").exists()
    ):
        pytest.skip("Chrome unavailable")
    items = [("Chart", px.bar(x=["a", "b"], y=[1, 2]))]
    assert b"Plotly.newPlot" in html_report("Chart", items)
    assert len(pdf("Chart", items)) > 5000
    assert len(excel("Chart", items)) > 5000
