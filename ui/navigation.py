import base64

import streamlit as st

from config.settings import ROOT

PAGES = {
    "Overview": "space_dashboard",
    "Data Explorer": "table_chart",
    "Data Cleaning": "cleaning_services",
    "Analysis": "query_stats",
    "Visualizations": "bar_chart",
    "Dashboard Builder": "dashboard_customize",
    "Reports": "description",
    "Project History": "history",
    "Settings": "settings",
}


def go(page):
    st.session_state.page = page
    st.rerun()


@st.dialog("Quick actions", icon=":material/bolt:")
def commands():
    options = ["Import data", "Save project", "Save as a copy", "New project", *PAGES]
    choice = st.selectbox(
        "Find a command or page", options, index=None, placeholder="Type to search…"
    )
    if st.button("Run", type="primary", disabled=choice is None):
        if choice in PAGES:
            go(choice)
        st.session_state.command = choice
        st.rerun()


def sidebar():
    state = st.session_state
    state.setdefault("page", "Overview")
    with st.sidebar:
        logo = base64.b64encode((ROOT / "assets/logo.svg").read_bytes()).decode()
        st.html(
            f'<div class="brand"><img width="35" alt="" src="data:image/svg+xml;base64,{logo}">DataScope</div>'
        )
        if st.button(
            "Quick actions",
            icon=":material/bolt:",
            shortcut="Ctrl+K",
            width="stretch",
            key="commands",
            help="Search actions and pages · Ctrl+K",
        ):
            commands()
        with st.container(gap="xxsmall"):
            for i, (name, icon) in enumerate(PAGES.items()):
                if i in (0, 5, 7):
                    st.html(
                        '<div class="group">'
                        + {0: "WORKSPACE", 5: "PUBLISH", 7: "MANAGE"}[i]
                        + "</div>"
                    )
                key = "navactive" if state.page == name else "nav"
                if st.button(
                    name,
                    key=key + str(i),
                    icon=f":material/{icon}:",
                    width="stretch",
                ):
                    go(name)
        st.divider()
        st.html('<div class="local"><span class="dot"></span> Local workspace</div>')
