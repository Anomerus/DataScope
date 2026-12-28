import json

import streamlit as st

from analytics.quality import profile
from cleaning.history import seek
from ui.components import done
from ui.controls import condition, edit_options, preview

GROUPS = {
    "Missing values": ["Fill missing", "Drop missing rows", "Drop sparse columns"],
    "Duplicates": ["Deduplicate"],
    "Formatting": [
        "Trim",
        "Lowercase",
        "Uppercase",
        "Title case",
        "Replace text",
        "Remove characters",
        "Map labels",
        "Format date",
        "Convert",
    ],
    "Transform": [
        "Calculate",
        "Date component",
        "Rename",
        "Remove columns",
        "Reorder",
        "Split",
        "Merge",
    ],
    "Filter": ["Filter rows"],
    "Restore": ["Restore original"],
}


def configure(df, types, action):
    op = dict(action=action)
    if action in (
        "Deduplicate",
        "Drop missing rows",
        "Remove columns",
        "Reorder",
        "Merge",
    ):
        default = [] if action in ("Merge", "Remove columns") else list(df)
        cols = st.multiselect(
            "Columns in selection order", list(df), default, key="multi" + action
        )
        if not cols:
            return
        op["columns"] = cols
        if action == "Deduplicate":
            st.caption(
                f"{df.duplicated(cols).sum():,} additional matches · keeps first occurrence"
            )
        if action == "Merge":
            op.update(
                name=st.text_input("Output column", "Combined"),
                sep=st.text_input("Separator", " "),
            )
            st.caption("A missing input produces a missing result.")
    elif action == "Drop sparse columns":
        op["threshold"] = st.slider("Remove columns missing at least (%)", 1, 100, 70)
    elif action == "Filter rows":
        op["filter"] = condition(df, "clean")
        op["keep"] = (
            st.radio("Matching rows", ["Keep", "Remove"], horizontal=True) == "Keep"
        )
    elif action == "Restore original":
        st.warning(
            "Replace the working copy with the original import. You can undo this step."
        )
    else:
        required = (
            "Numeric"
            if action == "Calculate"
            else "Date"
            if action in ("Date component", "Format date")
            else "Text"
            if action in GROUPS["Formatting"] and action != "Convert"
            else None
        )
        options = [c for c in df if not required or types[c] == required]
        if not options:
            st.info(f"Use Convert to prepare a {required} column first.")
            return
        c = st.selectbox("Column", options, format_func=lambda x: f"{x} · {types[x]}")
        op["column"] = c
        if action in ("Convert", "Rename"):
            return edit_options(action, c)
        if action == "Fill missing":
            st.caption(f"{df[c].isna().sum():,} missing cells")
            op["method"] = st.selectbox(
                "Replacement",
                (["Mean", "Median"] if types[c] == "Numeric" else [])
                + ["Mode", "Custom"],
                help="Mode uses the first most frequent value in sorted order.",
            )
            if op["method"] == "Custom":
                op["value"] = st.text_input("Replacement value")
        if action == "Format date":
            op["format"] = st.text_input("Display as text using", "%d/%m/%Y")
        if action == "Replace text":
            op.update(
                find=st.text_input("Find literal text"),
                replace=st.text_input("Replace with"),
            )
        if action == "Remove characters":
            op["remove"] = st.text_input("Characters to strip everywhere")
        if action == "Map labels":
            try:
                op["mapping"] = json.loads(
                    st.text_area(
                        "Exact label mapping", '{"NY":"New York","ny":"New York"}'
                    )
                )
            except ValueError:
                st.info("Enter a JSON object.")
                return
            if not isinstance(op["mapping"], dict) or not all(
                isinstance(v, str) for v in op["mapping"].values()
            ):
                st.warning("Use text labels.")
                return
        if action in ("Split", "Date component", "Calculate"):
            op["name"] = st.text_input("Output name or prefix", c + "_new")
        if action == "Split":
            op.update(
                sep=st.text_input("Split on", " "),
                parts=st.slider("Maximum parts", 2, 20, 2),
            )
        if action == "Date component":
            op["part"] = st.selectbox(
                "Component", ["year", "month", "day", "quarter", "dayofweek", "hour"]
            )
        if action == "Calculate":
            op["method"] = st.selectbox(
                "Function",
                [
                    "Add",
                    "Subtract",
                    "Multiply",
                    "Divide",
                    "Log",
                    "Absolute",
                    "Square",
                    "Square root",
                ],
            )
            if op["method"] in ("Add", "Subtract", "Multiply", "Divide"):
                op["other"] = st.selectbox(
                    "Second operand",
                    [None, *options],
                    format_func=lambda x: x or "Constant",
                )
                if not op["other"]:
                    op["value"] = st.number_input("Constant", value=1.0)
    return op


def render(p, d):
    q = d.memo("quality", profile)
    a, b, c = st.columns([4, 1, 1], vertical_alignment="center")
    a.caption(
        f"{q['nulls'].sum():,} missing values   ·   {q['duplicates'].sum():,} duplicate rows   ·   {d.cursor} applied steps"
    )
    for col, name, delta, shortcut in [
        (b, "Undo", -1, "Ctrl+Alt+Z"),
        (c, "Redo", 1, "Ctrl+Alt+Y"),
    ]:
        pos = d.cursor + delta
        if col.button(
            name,
            icon=f":material/{name.lower()}:",
            disabled=not 0 <= pos <= len(d.operations),
            shortcut=shortcut,
            width="stretch",
        ):
            with st.spinner("Rebuilding working copy…"):
                seek(d, pos)
            p.touch(f"{name} · {d.name}")
            done(name + " complete")
    left, right = st.columns([2, 1])
    with left, st.container(border=True):
        group = st.selectbox("Task", list(GROUPS))
        action = st.selectbox("Operation", GROUPS[group])
        op = configure(d.frame, q["types"], action)
        if op:
            if d.frame.size > 1000000:
                st.warning("Previewing this table may use significant memory.")
            preview(p, d, op)
    with right, st.container(border=True):
        st.subheader("Operation history")
        st.caption(
            "The original import is preserved. A new edit replaces undone steps."
        )
        for i, op in enumerate(d.operations):
            with st.expander(
                f"{i + 1}. {op['action']}" + (" · undone" if i >= d.cursor else "")
            ):
                st.json(op)
        if not d.operations:
            st.caption("No changes yet.")
        st.subheader("Missing cells")
        st.dataframe(q["nulls"].sort_values(ascending=False).rename("Missing"))
