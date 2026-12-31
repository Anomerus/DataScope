from html import escape

import streamlit as st

from config.settings import Preferences
from core.dataset_manager import Project
from core.project_manager import load, save
from database.db import pref
from ui.components import error, sample, upload
from ui.navigation import go, sidebar
from ui.pages import (
    analysis,
    cleaning,
    dashboard,
    explorer,
    history,
    overview,
    reports,
    settings,
    visualizations,
)
from ui.theme import apply_theme, resolve

VIEWS = {
    "Reports": reports,
    "Project History": history,
    "Settings": settings,
    "Dashboard Builder": dashboard,
    "Visualizations": visualizations,
    "Analysis": analysis,
    "Data Cleaning": cleaning,
    "Data Explorer": explorer,
    "Overview": overview,
}


def run():
    s = st.session_state
    if "project" not in s:
        s.prefs = Preferences(**pref("prefs", {}))
        last = pref("last")
        try:
            if s.prefs.startup == "Last project" and last:
                s.project = load(last)
            elif s.prefs.startup == "Blank project":
                s.project = Project()
            else:
                s.project = sample()
        except Exception as e:
            error(e)
            s.project = Project()
    p = s.project
    if s.get("page") != "Project History":
        s.pop("bundle", None)
    if s.get("page") != "Reports":
        s.pop("output", None)
    if s.get("page") not in ("Data Explorer", "Data Cleaning"):
        s.pop("pending", None)
    if st.config.get_option("theme.base") != resolve(s.prefs.theme).lower():
        apply_theme(s.prefs.theme)
        st.rerun()
    if s.get("active_dataset") != p.active:
        s.pop("output", None)
        s.pop("pending", None)
        for dataset in p.datasets.values():
            if dataset.id != p.active:
                dataset.cache.clear()
        s.active_dataset = p.active
    cmd = s.pop("command", None)
    if cmd == "Save as a copy":
        history.save_dialog(p)
    elif cmd == "New project":
        (history.confirm if p.dirty else history.open_project)("blank")
    sidebar()
    if p.dirty and p.version and s.prefs.autosave:
        try:
            with st.spinner("Saving locally…"):
                save(p)
        except Exception as e:
            error(e)
    a, b, savecol, c = st.columns([4, 2, 1.3, 1.2], vertical_alignment="center")
    a.html(
        f'<div class="crumb" data-theme="{resolve(s.prefs.theme)}" data-saves="{s.get("saves", 0)}" data-project-state="{"unsaved" if p.dirty else "clean"}"><span>Projects</span> &nbsp; / &nbsp; {escape(p.name)}</div>'
    )
    b.caption(
        "●  Unsaved changes"
        if p.dirty
        else "Local session"
        if not p.version
        else "✓  Saved locally"
    )
    with savecol.container(horizontal=True, gap="xxsmall", vertical_alignment="center"):
        if (
            st.button(
                "Save",
                icon=":material/save:",
                type="tertiary",
                shortcut="Ctrl+S",
                key="saveproject",
                help="Save project · Ctrl+S",
            )
            or cmd == "Save project"
        ):
            if not p.version:
                history.save_dialog(p)
            else:
                with st.spinner("Saving…"):
                    save(p)
                s.saves = s.get("saves", 0) + 1
                s.notice = "Project saved"
                st.rerun()
    if p.current:
        with st.sidebar.popover(
            "Find a column", icon=":material/search:", width="stretch"
        ):
            match = st.selectbox("Search columns", list(p.current.frame), index=None)
            if st.button("Inspect", disabled=match is None):
                s["inspect" + p.current.revision] = match
                go("Data Explorer")
    if c.button(
        "Settings", icon=":material/settings:", type="tertiary", key="shortcut"
    ):
        go("Settings")
    st.divider()
    if "notice" in s:
        st.toast(s.pop("notice"), icon="✅")
    a, b, c = st.columns([2.4, 1.55, 1], vertical_alignment="center")
    a.title(s.page)
    if p.datasets:
        ids = list(p.datasets)
        active = b.selectbox(
            "Active dataset",
            ids,
            index=ids.index(p.active),
            format_func=lambda k: (
                p.datasets[k].name
                + (" · " + str(ids.index(k) + 1) if len(ids) > 1 else "")
            ),
            label_visibility="collapsed",
        )
        if p.active != active:
            p.active = active
            p.dirty = True
            st.rerun()
    if (
        c.button(
            "Import data",
            type="primary",
            icon=":material/add:",
            width="stretch",
            shortcut="Ctrl+O",
            help="Import a file · Ctrl+O",
        )
        or cmd == "Import data"
    ):
        upload(p)
    if s.page in VIEWS and (p.current or s.page in ("Settings", "Project History")):
        VIEWS[s.page].render(p, p.current)
    else:
        with st.container(border=True):
            st.subheader("Start with a dataset")
            st.caption(
                "Import CSV, Excel, JSON or Parquet with Ctrl+O, or explore the built-in retail sample."
            )
            if st.button("Open project library", icon=":material/folder_open:"):
                go("Project History")
