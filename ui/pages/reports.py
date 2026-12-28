from datetime import datetime

import pandas as pd
import streamlit as st

from export.render import excel, html_report, metadata, pdf
from export.report import SECTIONS, blocks
from export.tabular import csv_bytes
from ui.components import error


def render(p, d):
    kind = st.radio("Output", ["PDF", "Excel", "HTML", "JSON", "CSV"], horizontal=True)
    st.caption(
        "CSV contains the entire working table. JSON contains analysis settings and selected report content. Spreadsheet exports prefix formula-like text with an apostrophe."
    )
    title = st.text_input("Report title", p.name + " · " + d.name)
    if kind == "CSV":
        st.dataframe(d.frame.head(10))
        items = []
        sections = []
        charts = []
        widgets = []
    else:
        sections = st.multiselect("Report sections", SECTIONS, SECTIONS[:6])
        charts = [k for k, v in p.charts.items() if v["dataset"] == d.id]
        widgets = [
            (k, i)
            for k, b in p.dashboards.items()
            if b["dataset"] == d.id
            for i in range(len(b["widgets"]))
        ]
        if "Charts" in sections:
            charts = st.multiselect(
                "Include charts",
                charts,
                charts,
                format_func=lambda k: p.charts[k]["title"],
            )
        if "Dashboard widgets" in sections:
            widgets = st.multiselect(
                "Include widgets",
                widgets,
                widgets,
                format_func=lambda x: (
                    p.dashboards[x[0]]["name"]
                    + " · "
                    + p.dashboards[x[0]]["widgets"][x[1]]["title"]
                ),
            )
        items = blocks(p, d, sections, charts, widgets)
        if not items:
            st.info("Select sections that contain data.")
            return
        with st.expander(f"Export preview · {len(items)} blocks"):
            for i, (h, v) in enumerate(items[:25]):
                st.text(h)
                if isinstance(v, pd.DataFrame):
                    st.dataframe(v.head(10))
                elif isinstance(v, str):
                    st.text(v)
                else:
                    st.plotly_chart(v, key="preview" + str(i), theme=None)
            st.caption("Preview shows up to 25 blocks and 10 rows per table.")
    include = kind == "Excel" and st.checkbox(
        "Include working data sheet (up to 500,000 cells)"
    )
    if kind in ("PDF", "Excel") and any(hasattr(v, "to_image") for _, v in items):
        st.warning(
            "Chart images require local Chrome and may take several seconds each. Interactive HTML works without a renderer."
        )
    signature = (
        p.id,
        p.version,
        d.revision,
        kind,
        title,
        sections,
        charts,
        widgets,
        include,
        repr(p.activity),
    )
    if st.button("Generate export", type="primary", icon=":material/download:"):
        with st.spinner("Generating local export…"):
            try:
                payload = {
                    "PDF": lambda: pdf(title, items),
                    "CSV": lambda: csv_bytes(d.frame),
                    "HTML": lambda: html_report(title, items),
                    "Excel": lambda: excel(title, items, d.frame if include else None),
                    "JSON": lambda: metadata(title, items, p.analysis.get(d.id, {})),
                }[kind]()
                suffix = "xlsx" if kind == "Excel" else kind.lower()
                st.session_state.output = (
                    signature,
                    payload,
                    "DataScope-"
                    + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                    + "."
                    + suffix,
                )
            except Exception as e:
                error(e)
    result = st.session_state.get("output")
    if result and result[0] == signature:
        st.download_button("Download " + kind, result[1], result[2], on_click="ignore")
