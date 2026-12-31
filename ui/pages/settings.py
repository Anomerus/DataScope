import streamlit as st

from config.settings import HOME, VERSION, Preferences
from core.dataset_manager import Project
from core.updates import available_version
from database.db import store
from ui.components import done
from ui.pages.history import switch
from ui.theme import apply_theme
from visualization.charts import PALETTES


def render(p, d):
    prefs = st.session_state.prefs

    def select(label, choices, value):
        return st.selectbox(label, choices, index=choices.index(value))

    with st.form("preferences"):
        st.subheader("Workspace preferences")
        theme = select("Appearance", ["Dark", "Light", "Windows"], prefs.theme)
        startup = select(
            "At startup",
            ["Last project", "Sample project", "Blank project"],
            prefs.startup,
        )
        auto = st.checkbox(
            "Autosave changes to saved projects",
            prefs.autosave,
            help="Includes working data. New projects require one manual save first.",
        )
        a, b = st.columns(2)
        with a:
            size = st.number_input("Rows per page", 10, 500, prefs.page_size, 10)
            places = st.slider("Decimal places", 0, 8, prefs.decimals)
        with b:
            date = select(
                "Date format",
                ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d %b %Y"],
                prefs.date_format,
            )
            decimal = select("Decimal separator", [".", ","], prefs.decimal)
        palette = select("Default chart palette", list(PALETTES), prefs.palette)
        if st.form_submit_button("Save preferences", type="primary"):
            new = Preferences(
                theme=theme,
                startup=startup,
                page_size=size,
                decimals=places,
                date_format=date,
                decimal=decimal,
                palette=palette,
                autosave=auto,
            )
            store("prefs", new.model_dump())
            st.session_state.prefs = new
            apply_theme(theme)
            done("Preferences saved")
    with st.container(border=True):
        st.subheader("Project defaults")
        current = p.settings.get("palette", "Follow preferences")
        colors = select(
            "Palette for new charts", ["Follow preferences", *PALETTES], current
        )
        if st.button("Apply to this project"):
            p.settings["palette"] = colors
            p.touch("Updated project defaults")
            done("Project defaults updated")
    st.subheader("Desktop app")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption("DataScope " + VERSION + " · Windows x64")
        check = st.button(
            "Check for updates",
            icon=":material/update:",
            help="Contacts GitHub only when you click. No project data is sent.",
        )
    if check:
        try:
            with st.spinner("Checking GitHub releases…"):
                newer = available_version()
            if newer:
                st.info(
                    f"DataScope {newer} is available on GitHub in Anomerus/DataScope → Releases."
                )
            else:
                st.success("No newer stable version is available.")
        except (OSError, ValueError, TypeError, KeyError):
            st.warning("Could not check GitHub. Try again when you are online.")
    st.subheader("Local storage")
    st.text(str(HOME))
    st.caption(
        "Projects and diagnostics stay on this computer. The library is not encrypted. Close DataScope before copying the folder for backup."
    )
    st.caption(
        "Ctrl+K opens quick actions. Ctrl+O imports data. Ctrl+S saves. In Data Cleaning use Ctrl+Z to undo and Ctrl+Y to redo."
    )
    with st.popover("Reset workspace"):
        st.warning(
            "Start blank and discard unsaved work. Saved projects remain available."
        )
        if st.button("Confirm reset"):
            switch(Project())
