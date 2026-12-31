from html import escape
from pathlib import Path
from traceback import extract_tb

import streamlit as st

from analytics.quality import kind, size
from config.settings import ROOT
from core.dataset_manager import Dataset, Project
from core.importer import Options, read
from core.logger import log


def sample():
    p = Project("Retail analytics · Sample")
    f = ROOT / "sample_data/Retail orders.csv"
    data = f.read_bytes()
    df, _ = read(f.name, data, Options(header="First row", dates=["Order date"]))
    p.add(Dataset(f.name, df, len(data)))
    p.dirty = False
    return p


def error(e):
    location = extract_tb(e.__traceback__)[-1]
    log.warning(
        "%s in %s, line %s (%s)",
        type(e).__name__,
        Path(location.filename).name,
        location.lineno,
        location.name,
    )
    message = (
        str(e)[:320]
        if isinstance(e, (ValueError, KeyError, TypeError))
        else "Access denied. Close the file in other apps and check folder permissions."
        if isinstance(e, PermissionError)
        else "The file is unavailable. Check that it still exists and try again."
        if isinstance(e, FileNotFoundError)
        else "There is not enough memory. Close other projects or try a smaller dataset."
        if isinstance(e, MemoryError)
        else "Could not complete this action. Check the file, options and available disk space."
    )
    st.error(message.replace("[", r"\[").replace("<", "&lt;"))


def done(text):
    st.session_state.notice = text
    st.rerun()


def metric(label, value, icon, color="#88a4ff", hint=""):
    st.html(
        f"""<div class="tile"><div class="tiletop"><span>{escape(label)}</span><i style="color:{color};background:{color}18">{icon}</i></div><b>{escape(str(value))}</b><div class="muted">{escape(hint)}</div></div>"""
    )


def display(df):
    prefs = st.session_state.prefs
    formats = {}
    for c in df:
        if kind(df[c]) == "Date":
            formats[c] = lambda x: x.strftime(prefs.date_format)
        elif kind(df[c]) == "Numeric" and df[c].dtype.kind == "f":
            formats[c] = lambda x: f"{x:.{prefs.decimals}f}".replace(".", prefs.decimal)
    return df.style.format(formats, na_rep="NULL")


@st.dialog("Import a dataset", width="large")
def upload(p):
    f = st.file_uploader(
        "Drop a file here or browse", type=["csv", "xls", "xlsx", "parquet", "json"]
    )
    if not f:
        st.caption(
            "Local only · 64 MiB per file · up to 500,000 rows, 500 columns and 8 million cells."
        )
        if st.button("Add sample orders"):
            p.add(sample().current)
            done("Sample added")
        return
    from core.importer import sheets

    try:
        data = f.getvalue()
        ext = f.name.lower().split(".")[-1]
        opts = Options(decimal=st.session_state.prefs.decimal)
        a, b, c = st.columns(3)
        if ext in ("xls", "xlsx"):
            opts.sheet = a.selectbox("Worksheet", sheets(f.name, data))
        if ext == "csv":
            opts.sep = a.selectbox(
                "Delimiter",
                ["Auto", ",", ";", "|", "\t"],
                format_func=lambda x: "Tab" if x == "\t" else x,
            )
        if ext in ("json", "csv"):
            opts.encoding = b.selectbox(
                "Encoding", ["utf-8-sig", "cp1252", "utf-16", "latin1"]
            )
        if ext in ("csv", "xls", "xlsx"):
            opts.header = c.selectbox("Header", ["Auto", "First row", "No header"])
            a, b, c = st.columns(3)
            opts.decimal = a.selectbox(
                "Decimal", [".", ","], index=int(opts.decimal == ",")
            )
            opts.thousands = b.selectbox(
                "Thousands",
                [None, ",", ".", " "],
                format_func=lambda x: "Space" if x == " " else x or "None",
            )
            opts.as_text = c.checkbox("Read as text")
        if ext != "parquet":
            tokens = st.text_input(
                "Additional missing markers (separate with |)", placeholder="NA|unknown"
            )
            opts.missing = (
                [""] if st.checkbox("Treat blanks as missing", True) else []
            ) + ([v for v in tokens.split("|") if v])
        if len(data) > 8 * 1024**2 and not st.checkbox(
            "This file may take time and memory. Prepare preview."
        ):
            return
        with st.spinner("Reading and validating…"):
            signature = (f.file_id, opts.model_dump_json())
            cached = st.session_state.get("import_preview")
            if not cached or cached[0] != signature:
                progress = st.empty()
                cancel = st.empty()
                if len(data) > 8 * 1024**2 and cancel.button("Cancel preview"):
                    st.info("Preview cancelled. Change an option to retry.")
                    return

                def notify(fraction, message):
                    if len(data) > 8 * 1024**2:
                        progress.progress(fraction, text=message)

                try:
                    df, warnings = read(f.name, data, opts, notify)
                    st.session_state.import_preview = (signature, df, warnings)
                finally:
                    progress.empty()
                    cancel.empty()
            else:
                _, df, warnings = cached
            opts.dates = st.multiselect("Parse as dates", list(df))
            if opts.dates:
                opts.day_first = st.checkbox("Day first")
                from core.importer import parse_dates

                df = parse_dates(df.copy(deep=False), opts)
        st.text(
            f"{f.name}   ·   {size(len(data))}   ·   {len(df):,} rows   ·   {len(df.columns)} columns"
        )
        for msg in warnings:
            st.text(msg)
        st.dataframe(df.head(10), hide_index=True)
        with st.expander("Detected column types"):
            st.dataframe(df.dtypes.astype(str).rename("Type"))
        if st.button("Import dataset", type="primary", icon=":material/add:"):
            p.add(Dataset(f.name, df, len(data), warnings))
            st.session_state.pop("import_preview", None)
            st.session_state.page = "Overview"
            done("Dataset imported")
    except Exception as e:
        error(e)
