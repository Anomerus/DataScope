import streamlit as st

from core.dataset_manager import Project
from core.project_manager import activate, load, save
from database.db import delete, favorite, recent, store
from ui.components import done, error, sample


def switch(project):
    state = st.session_state
    prefs = state.prefs
    state.clear()
    state.prefs = prefs
    state.project = project
    state.page = "Overview"
    if not project.version:
        store("last", None)
    done("Workspace ready")


@st.dialog("Save project")
def save_dialog(p):
    title = st.text_input("Project name", p.name + " copy" if p.version else p.name)
    st.caption("Includes original data and working copies in the local library.")
    if st.button("Save as new project", type="primary"):
        try:
            with st.spinner("Writing snapshot…"):
                save(p, title, copy=True)
            done("Project saved")
        except Exception as e:
            error(e)


@st.dialog("Switch projects")
def confirm(key):
    st.warning("Discard the current unsaved changes?")
    if st.button("Discard and continue", type="primary"):
        open_project(key)


def open_project(key):
    switch(
        Project() if key == "blank" else sample() if key == "sample" else activate(key)
    )


def render(p, d):
    with st.container(horizontal=True):
        if st.button("New project", icon=":material/add:"):
            (confirm if p.dirty else open_project)("blank")
        if st.button("Try sample"):
            (confirm if p.dirty else open_project)("sample")
        if st.button("Save as"):
            save_dialog(p)
        if p.version:
            with st.popover("Rename project"):
                name = st.text_input("New name", p.name)
                if st.button("Rename and save"):
                    save(p, name)
                    done("Project renamed")
    st.subheader("Local library")
    projects = recent()
    if not projects:
        st.info("Save your project to return to it later.")
    for row in projects:
        key = row["id"]
        with st.container(border=True):
            a, b, c, e = st.columns([5, 1, 1, 1], vertical_alignment="center")
            a.text(row["name"])
            a.caption(
                f"Last opened or saved {row['touched']} UTC · revision {row['version']}"
            )
            if b.button(
                "★" if row["favorite"] else "☆", key="fav" + key, help="Toggle favorite"
            ):
                favorite(key, not row["favorite"])
                st.rerun()
            if a.button(
                "Duplicate project",
                key="copy" + key,
                type="tertiary",
                icon=":material/content_copy:",
            ):
                copy = load(key)
                base = copy.name[:85] + " copy"
                names = {row["name"].casefold() for row in projects}
                title = base
                n = 2
                while title.casefold() in names:
                    title = f"{base} {n}"
                    n += 1
                save(copy, title, copy=True, remember=False)
                done("Project duplicated")
            if c.button("Open", key="open" + key):
                (confirm if p.dirty else open_project)(key)
            with e.popover("Delete"):
                st.warning("This deletes the saved project, original and edits.")
                if st.button("Permanently delete", key="delete" + key):
                    delete(key, row["version"])
                    if p.id == key:
                        switch(Project())
                    done("Project deleted")
    st.subheader("Recent files in this project")
    for item in reversed(list(p.datasets.values())):
        if st.button(item.name, key="file" + item.id, icon=":material/table_chart:"):
            p.active = item.id
            p.dirty = True
            st.session_state.page = "Overview"
            st.rerun()
