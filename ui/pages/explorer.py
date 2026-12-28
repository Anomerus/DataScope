import pandas as pd
import streamlit as st

from analytics.quality import kind, profile
from core.filtering import filter_rows
from ui.components import display
from ui.controls import edit_options, filters, preview


def render(p, d):
    df = d.frame
    q = d.memo("quality", profile)
    a, b, c = st.columns([3, 2, 1], vertical_alignment="bottom")
    query = a.text_input(
        "Search all columns", icon=":material/search:", placeholder="Find a value…"
    )
    sort = b.selectbox(
        "Sort by", [None, *df], format_func=lambda x: x or "Source order"
    )
    desc = c.checkbox("Descending")
    with st.expander("Visible columns and types"):
        cols = st.multiselect(
            "Show columns",
            list(df),
            default=list(df),
            format_func=lambda x: f"{x} · {q['types'][x]}",
            key="visible" + d.revision,
        )
    specs = filters(df, "explore" + d.revision)
    view = filter_rows(df, specs, query)
    if sort:
        view = view.sort_values(sort, ascending=not desc, kind="stable")
    a, b, c, e = st.columns([3, 1, 1, 1], vertical_alignment="bottom")
    size = b.number_input(
        "Rows per page", 10, 500, st.session_state.prefs.page_size, 10
    )
    pages = max(1, (len(view) + size - 1) // size)
    page = c.number_input("Page", 1, pages, 1)
    if e.button("Refresh", icon=":material/refresh:"):
        d.cache.clear()
        st.rerun()
    a.caption(
        f"{len(view):,} matching rows · page {page} of {pages} · amber duplicates · red nulls"
    )
    if cols:
        chunk = view.iloc[(page - 1) * size : page * size][cols]
        dup = q["duplicates"]

        def paint(frame):
            styles = pd.DataFrame("", index=frame.index, columns=frame.columns)
            styles.loc[dup.reindex(frame.index)] = "background-color: #493725"
            return styles.mask(
                frame.isna(), "background-color: #612e38; color: #ffb5b5"
            )

        event = st.dataframe(
            display(chunk).apply(paint, axis=None),
            key="grid" + d.revision + str(hash(tuple(chunk.index))),
            on_select="rerun",
            selection_mode="multi-row",
            height=410,
        )
        if event.selection.rows:
            st.caption("Selected rows")
            st.dataframe(chunk.iloc[event.selection.rows])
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
