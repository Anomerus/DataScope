import pandas as pd
import streamlit as st

from analytics.quality import kind, profile
from core.filtering import filter_rows
from export.tabular import csv_bytes
from ui.components import display, done
from ui.controls import edit_options, filters, preview

SCOPES = ["All rows", "Missing values", "Duplicate rows"]


def open_view(d, view):
    state = st.session_state
    state["filter_epoch"] = state.get("filter_epoch", 0) + 1
    state["view_" + d.id] = (d.revision, view)
    state.pop("selection_" + d.id, None)
    state.pop("result_" + d.id, None)
    state.page = "Data Explorer"
    st.rerun()


def results(frame, view, duplicates):
    data = frame
    if view["scope"] == "Missing values":
        data = frame.loc[frame.isna().any(axis=1)]
    elif view["scope"] == "Duplicate rows":
        data = frame.loc[duplicates]
    data = filter_rows(data, view["filters"], view["query"])
    if view["sort"]:
        data = data.sort_values(view["sort"], ascending=not view["desc"], kind="stable")
    return data


def render(p, d):
    if "pending_view" in st.session_state:
        open_view(d, st.session_state.pop("pending_view"))
    df = d.frame
    q = d.memo("quality", profile)
    state = st.session_state
    current = "view_" + d.id
    revision, initial = state.get(current, (None, {}))
    if revision != d.revision:
        initial = {}
    saved = p.settings.get("views", {}).get(d.id, {})
    a, b, c = st.columns([3, 2, 1.5], vertical_alignment="bottom")
    query = a.text_input(
        "Search all columns",
        initial.get("query", ""),
        icon=":material/search:",
        placeholder="Find a value…",
    )
    scope = b.selectbox(
        "Show rows", SCOPES, index=SCOPES.index(initial.get("scope", "All rows"))
    )
    if c.button("Clear view", icon=":material/filter_alt_off:", width="stretch"):
        open_view(d, {})
    with st.expander("Sort and visible columns"):
        a, b = st.columns([3, 1], vertical_alignment="bottom")
        sort = a.selectbox(
            "Sort by",
            [None, *df],
            index=[None, *df].index(initial.get("sort")),
            format_func=lambda x: x or "Source order",
        )
        desc = b.checkbox("Descending", initial.get("desc", False))
        cols = st.multiselect(
            "Show columns",
            list(df),
            default=initial.get("columns", list(df)),
            format_func=lambda x: f"{x} · {q['types'][x]}",
        )
    specs = filters(
        df,
        "explore" + d.revision + str(state.get("filter_epoch", 0)) + "_",
        initial.get("filters"),
    )
    config = dict(
        query=query, scope=scope, sort=sort, desc=desc, columns=cols, filters=specs
    )
    state[current] = (d.revision, config)
    with st.container(horizontal=True, vertical_alignment="center"):
        with st.popover("Saved views", icon=":material/bookmarks:"):
            if saved:
                chosen = st.selectbox("Saved view", list(saved))
                a, b = st.columns(2)
                if a.button("Apply view"):
                    view = saved[chosen]
                    required = [
                        *view["columns"],
                        *[f["column"] for f in view["filters"]],
                    ]
                    if view["sort"]:
                        required.append(view["sort"])
                    if set(required).difference(df):
                        st.warning(
                            "Some columns were removed. Save a new view with the current columns."
                        )
                    else:
                        state.pending_view = view
                        st.rerun()
                if b.button("Delete view"):
                    del saved[chosen]
                    p.touch("Deleted view · " + chosen)
                    done("View deleted")
            else:
                st.caption(
                    "Save your search, filters, sorting and columns for this dataset."
                )
            with st.form("newview" + d.id, clear_on_submit=True):
                name = st.text_input("View name", max_chars=75).strip()
                if st.form_submit_button("Save view", disabled=not cols):
                    if not name or name in saved:
                        st.warning("Use a new, nonempty view name.")
                    else:
                        p.settings.setdefault("views", {}).setdefault(d.id, {})[
                            name
                        ] = config
                        p.touch("Saved view · " + name)
                        done("View saved")
        if st.button("Refresh", icon=":material/refresh:"):
            d.cache.clear()
            st.rerun()
        export = st.container(horizontal=True)
    if not cols:
        st.info("Select at least one visible column above.")
        return
    signature = repr(config)
    if d.cache.get("view_spec") != signature or "view_index" not in d.cache:
        with st.spinner("Finding matching rows…"):
            view = results(df, config, q["duplicates"])
        d.cache.update(view_spec=signature, view_index=view.index)
    else:
        index = d.cache["view_index"]
        view = df if index.equals(df.index) else df.loc[index]
    a, b, c = st.columns([3, 1.2, 1], vertical_alignment="bottom")
    size = b.number_input(
        "Rows per page",
        10,
        500,
        state.prefs.page_size,
        10,
        key="size" + d.id,
        persist_state="session",
    )
    pages = max(1, (len(view) + size - 1) // size)
    token = (d.revision, signature, size)
    if state.get("result_" + d.id) != token:
        state["result_" + d.id] = token
        state.pop("page" + d.id, None)
    page = c.number_input(
        "Page", 1, pages, 1, key="page" + d.id, persist_state="session"
    )
    a.caption(
        f"{len(view):,} of {len(df):,} rows · {len(specs)} filters · page {page} of {pages}"
    )
    chunk = view.iloc[(page - 1) * size : page * size][cols]

    def paint(frame):
        styles = pd.DataFrame("", index=frame.index, columns=frame.columns)
        styles.loc[q["duplicates"].reindex(frame.index)] = (
            "background-color: #493725; color: #ffe3b2"
        )
        return styles.mask(frame.isna(), "background-color: #612e38; color: #ffb5b5")

    selection_key = "selection_" + d.id
    grid = (token, page)
    last, selected = state.get(selection_key, (None, []))
    event = st.dataframe(
        display(chunk).apply(paint, axis=None),
        key="grid" + d.revision + str(hash(grid)),
        on_select="rerun",
        selection_mode="multi-row",
        height=410,
        selection_default={"selection": {"rows": selected if last == grid else []}},
    )
    selected = event.selection.rows
    state[selection_key] = (grid, selected)
    export.download_button(
        "Export filtered CSV",
        lambda: csv_bytes(view[cols]),
        "DataScope-filtered.csv",
        "text/csv",
        on_click="ignore",
        icon=":material/download:",
        help="All matching rows across pages, in visible column order.",
    )
    if selected:
        picked = chunk.iloc[selected]
        export.download_button(
            f"Export selected ({len(selected)})",
            lambda: csv_bytes(picked),
            "DataScope-selection.csv",
            "text/csv",
            on_click="ignore",
        )
        st.caption("Selected rows")
        st.dataframe(picked)
    with st.container(border=True):
        st.subheader("Column inspector")
        c = st.selectbox("Choose a column", list(df), key="inspect" + d.revision)
        s = df[c]
        info = {
            "Column": c,
            "Type": str(s.dtype),
            "Unique": s.nunique(),
            "Missing": s.isna().sum(),
            "Missing %": round(s.isna().mean() * 100, 2) if len(s) else None,
        }
        if kind(s) in ("Numeric", "Date"):
            info.update(Minimum=str(s.min()), Maximum=str(s.max()))
        st.dataframe(pd.DataFrame([info]), hide_index=True)
        st.text("Sample · " + ", ".join(s.dropna().head(6).astype(str)))
        with st.expander("Rename or change type"):
            op = edit_options(
                st.radio("Operation", ["Rename", "Convert"], horizontal=True), c
            )
            preview(p, d, op)
