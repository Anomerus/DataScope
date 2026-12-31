import streamlit as st

from core.dataset_manager import Project
from core.portable import bundle, unbundle
from core.project_manager import activate, load, manifest, save
from database.db import delete, favorite, recent, snapshots, store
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
            st.session_state.saves = st.session_state.get("saves", 0) + 1
            done("Project saved")
        except Exception as e:
            error(e)


@st.dialog("Switch projects")
def confirm(key):
    st.warning("Discard the current unsaved changes?")
    if st.button("Discard and continue", type="primary"):
        open_project(key)


def open_project(key):
    if isinstance(key, Project):
        switch(key)
        return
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
    with st.expander("Transfer a project", icon=":material/swap_horiz:"):
        st.caption(
            "Includes original data, edits, charts, dashboards and saved views. Only open .datascope files from trusted sources. Maximum 64 MiB."
        )
        if st.button("Prepare portable copy"):
            with st.spinner("Packing project…"):
                st.session_state.bundle = (
                    p.id,
                    p.version,
                    manifest(p),
                    p.active,
                    bundle(p),
                )
        packed = st.session_state.get("bundle")
        if packed and packed[:4] == (p.id, p.version, manifest(p), p.active):
            st.download_button(
                "Download project",
                packed[4],
                "Project.datascope",
                "application/octet-stream",
                on_click="ignore",
            )
        transfer = st.file_uploader("Open a portable project", type=["datascope"])
        if transfer and st.button("Open as a new project"):
            with st.spinner("Validating project and replaying edits…"):
                imported = unbundle(transfer.getvalue())
            (confirm if p.dirty else open_project)(imported)

    if p.version:
        with st.expander("Recovery snapshots", icon=":material/restore:"):
            versions = [dict(row) for row in snapshots(p.id)]
            st.caption(
                "The last five saved revisions of this project are kept locally. Restoring opens a new, unsaved copy. Deleting a project also deletes its snapshots."
            )
            if versions:
                chosen = st.selectbox(
                    "Previous revision",
                    versions,
                    format_func=lambda row: (
                        f"Revision {row['version']} · {row['created']} UTC"
                    ),
                )
                if st.button("Restore as a copy"):
                    with st.spinner("Restoring project…"):
                        restored = load(p.id, chosen["version"])
                    (confirm if p.dirty else open_project)(restored)
            else:
                st.info("A snapshot will appear after your next save.")

    st.subheader("Local library")
    projects = recent()
    if not projects:
        st.info("Save your project to return to it later.")
    else:
        left, middle, right = st.columns([3, 2, 1.4], vertical_alignment="bottom")
        query = (
            left.text_input(
                "Search projects", placeholder="Project name", icon=":material/search:"
            )
            .strip()
            .casefold()
        )
        order = middle.selectbox(
            "Sort projects", ["Favorites first", "Most recent", "Name A–Z", "Name Z–A"]
        )
        only = right.checkbox("Favorites only")
        projects = [
            row
            for row in projects
            if query in row["name"].casefold() and (not only or row["favorite"])
        ]
        if order == "Most recent":
            projects.sort(key=lambda row: row["touched"], reverse=True)
        elif order.startswith("Name"):
            projects.sort(
                key=lambda row: row["name"].casefold(), reverse=order == "Name Z–A"
            )
        if not projects:
            st.info(
                "No matching projects. Try a different name or clear the favorites filter."
            )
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
                names = {row["name"].casefold() for row in recent()}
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
                st.warning(
                    "This deletes the saved project, original, edits and recovery snapshots."
                )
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
