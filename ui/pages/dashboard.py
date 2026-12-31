from copy import deepcopy

import streamlit as st

from analytics.quality import profile
from core.filtering import filter_rows
from ui.components import display, done
from ui.controls import filters
from ui.theme import styled
from visualization.dashboard import create, widget_value


def add(p, d):
    t = st.selectbox("Widget", ["KPI", "Chart", "Table", "Text", "Statistics"])
    nums = [c for c, k in d.memo("quality", profile)["types"].items() if k == "Numeric"]
    w = dict(type=t)
    if t == "Chart":
        keys = [k for k, v in p.charts.items() if v["dataset"] == d.id]
        if not keys:
            st.info("Save a chart in Visualizations first.")
            return
        k = st.selectbox(
            "Saved chart", keys, format_func=lambda x: p.charts[x]["title"]
        )
        w["config"] = deepcopy(p.charts[k])
    if t == "KPI":
        w["metric"] = st.selectbox(
            "Measure",
            ["Rows"] + (["Mean", "Median", "Sum", "Min", "Max"] if nums else []),
        )
        if w["metric"] != "Rows":
            w["column"] = st.selectbox("Measure column", nums)
    if t in ("Table", "Statistics"):
        options = list(d.frame) if t == "Table" else nums
        w["columns"] = st.multiselect("Columns", options, options[:5])
        if not w["columns"]:
            return
        if t == "Table":
            w["limit"] = st.slider("Rows to show", 5, 100, 10)
    if t == "Text":
        w["text"] = st.text_area("Description")
    w["title"] = st.text_input(
        "Widget title", w.get("config", {}).get("title", w.get("metric", t))
    )
    if st.button("Add widget", type="primary", disabled=not w["title"].strip()):
        return w


def render(p, d):
    ids = [k for k, v in p.dashboards.items() if v["dataset"] == d.id]
    a, b = st.columns([3, 1], vertical_alignment="bottom")
    with b.popover("New dashboard", icon=":material/add:", width="stretch"):
        name = st.text_input("Name", "My dashboard")
        if st.button("Create", disabled=not name.strip()):
            st.session_state["board" + d.id] = create(p, d, name)
            done("Dashboard created")
    if not ids:
        st.info(
            "Create your first dashboard, then add a KPI, a saved chart, or a table."
        )
        return
    key = a.selectbox(
        "Dashboard",
        ids,
        format_func=lambda k: p.dashboards[k]["name"],
        key="board" + d.id,
    )
    board = p.dashboards[key]
    widgets = board["widgets"]

    def changed():
        p.touch("Updated dashboard · " + board["name"])
        done("Dashboard updated")

    a, b, c = st.columns(3)
    with a.popover("Add widget", width="stretch", icon=":material/add:"):
        w = add(p, d)
        if w:
            widgets.append(w)
            changed()
    with b.popover("Manage dashboard", width="stretch"):
        name = st.text_input("Dashboard title", board["name"], key="boardtitle" + key)
        layout = st.selectbox(
            "Columns per row", [1, 2, 3], index=board["layout"] - 1, key="layout" + key
        )
        if st.button("Save dashboard", disabled=not name.strip()):
            board.update(name=name, layout=layout)
            changed()
        if st.button("Duplicate dashboard"):
            create(p, d, board["name"] + " copy", board)
            done("Copy created")
        if st.checkbox("Delete this dashboard and all its widgets") and st.button(
            "Confirm deletion"
        ):
            del p.dashboards[key]
            changed()
    with c.popover("Shared filters", width="stretch"):
        st.json(board["filters"], expanded=False)
        specs = filters(d.frame, "dash" + key + d.revision)
        if st.button("Replace filters"):
            board["filters"] = specs
            changed()
        if st.button("Clear filters"):
            board["filters"] = []
            changed()
    try:
        df = filter_rows(d.frame, board["filters"])
    except (ValueError, TypeError, KeyError):
        st.warning("A filter column changed. Clear the shared filters.")
        return
    st.caption(
        f"{len(df):,} matching rows · {len(board['filters'])} filters · {len(widgets)} widgets"
    )
    if not widgets:
        st.info("Choose Add widget to start building.")
    for i, w in enumerate(widgets):
        if i % board["layout"] == 0:
            row = st.columns(board["layout"])
        wid = key + str(i)
        with row[i % board["layout"]], st.container(border=True):
            with st.popover("Edit widget", icon=":material/edit:"):
                title = st.text_input(
                    "Title", w["title"], key="title" + wid + w["title"]
                )
                if st.button(
                    "Apply title", key="apply" + wid, disabled=not title.strip()
                ):
                    w["title"] = title
                    changed()
                for delta, label in [(-1, "Earlier"), (1, "Later")]:
                    if st.button(
                        label,
                        key=label + wid,
                        disabled=not 0 <= i + delta < len(widgets),
                    ):
                        widgets.insert(i + delta, widgets.pop(i))
                        changed()
                if st.checkbox("Remove widget", key="remove" + wid) and st.button(
                    "Confirm", key="confirm" + wid
                ):
                    widgets.pop(i)
                    changed()
            try:
                value = widget_value(df, w)
                if w["type"] == "Chart":
                    st.plotly_chart(styled(value), theme=None, key="fig" + wid)
                elif w["type"] == "KPI":
                    st.metric(
                        w["title"],
                        str(value) if w["metric"] == "Rows" else f"{value:,.2f}",
                    )
                else:
                    st.text(w["title"])
                    if w["type"] == "Text":
                        st.text(value)
                    else:
                        st.dataframe(display(value))
            except (TypeError, ValueError, KeyError, AttributeError):
                st.warning("Check the widget columns, data types and filters.")
