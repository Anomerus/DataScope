import streamlit as st

from config.settings import HOME, Preferences
from core.dataset_manager import Project
from database.db import store
from ui.components import done
from ui.pages.history import switch
from visualization.charts import PALETTES


def render(p, d):
    prefs = st.session_state.prefs

    def select(label, choices, value):
        return st.selectbox(label, choices, index=choices.index(value))

    with st.form("preferences"):
        st.subheader("Workspace preferences")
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
    st.subheader("Local storage")
    st.text(str(HOME))
    st.caption(
        "Projects and diagnostics stay on this computer. The library is not encrypted. Close DataScope before copying the folder for backup."
    )
    st.caption(
        "Ctrl+Shift+O imports data. Ctrl+Alt+S saves. In Data Cleaning use Ctrl+Alt+Z and Ctrl+Alt+Y to undo or redo."
    )
    with st.popover("Reset workspace"):
        st.warning(
            "Start blank and discard unsaved work. Saved projects remain available."
        )
        if st.button("Confirm reset"):
            switch(Project())
