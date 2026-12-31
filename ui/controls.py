import streamlit as st

from analytics.quality import kind
from cleaning.history import commit
from cleaning.transform import transform
from ui.components import display, done, error


def condition(df, key, fixed=None, initial=None):
    initial = initial or {}
    c = fixed or st.selectbox(
        "Filter column",
        list(df),
        index=list(df).index(initial["column"]) if initial.get("column") in df else 0,
        key=key + "col",
    )
    if initial.get("column") != c:
        initial = {}
    s = df[c]
    key += str(df.columns.get_loc(c)) + "-"
    choices = ["Contains", "Equals", "In list", "Missing", "Present"]
    if s.notna().any():
        if kind(s) == "Numeric":
            choices.insert(0, "Range")
        if kind(s) == "Date":
            choices.insert(0, "Dates")
    op = st.selectbox(
        "Condition",
        choices,
        index=choices.index(initial["condition"])
        if initial.get("condition") in choices
        else 0,
        key=key + "op",
    )
    if initial.get("condition") != op:
        initial = {}
    spec = dict(column=c, condition=op)
    if op == "Range":
        a, b = st.columns(2)
        spec.update(
            low=a.number_input(
                "From", value=initial.get("low", float(s.min())), key=key + "lo"
            ),
            high=b.number_input(
                "Through", value=initial.get("high", float(s.max())), key=key + "hi"
            ),
        )
    elif op == "Dates":
        a, b = st.columns(2)
        spec.update(
            low=str(
                a.date_input(
                    "From",
                    initial.get("low", s.min().date()),
                    key=key + "from",
                )
            ),
            high=str(
                b.date_input(
                    "Through",
                    initial.get("high", s.max().date()),
                    key=key + "to",
                )
            ),
        )
    elif op == "In list":
        spec["values"] = st.multiselect(
            "Values",
            s.dropna().astype(str).drop_duplicates().head(500).tolist(),
            accept_new_options=True,
            default=initial.get("values", []),
            key=key + "values",
            help="First 500 distinct values shown. Type to add others.",
        )
    elif op not in ("Missing", "Present"):
        spec["value"] = st.text_input(
            "Match text", initial.get("value", ""), key=key + "value"
        )
    return spec


def filters(df, key, initial=None):
    initial = initial or []
    with st.expander("Filters"):
        count = st.number_input(
            "Number of conditions", 0, 5, len(initial), key=key + "count"
        )
        return [
            condition(
                df, key + str(i), initial=initial[i] if i < len(initial) else None
            )
            for i in range(count)
        ]


def edit_options(action, c):
    op = dict(action=action, column=c)
    if action == "Rename":
        op["name"] = st.text_input("New column name", c)
    else:
        op["target"] = st.selectbox(
            "New type", ["Text", "Integer", "Decimal", "Date", "Boolean"]
        )
        if op["target"] == "Date":
            op["format"] = st.text_input(
                "Input date format", placeholder="%d/%m/%Y or blank for automatic"
            )
    return op


def preview(p, d, op):
    if st.button("Preview changes", icon=":material/preview:"):
        with st.spinner("Checking transformation…"):
            try:
                st.session_state.pending = (
                    d.revision,
                    op,
                    transform(d.frame, op, d.original),
                )
            except Exception as e:
                st.session_state.pop("pending", None)
                error(e)
    pending = st.session_state.get("pending")
    if pending and pending[:2] == (d.revision, op):
        new = pending[2]
        st.write(
            f"**{op['action']}** · {len(d.frame):,} → {len(new):,} rows · {d.frame.shape[1]} → {new.shape[1]} columns"
        )
        st.json(op, expanded=False)
        old = d.frame
        common = old.columns.intersection(new.columns)
        positions = old.index[:10]
        if len(new) == len(old) and len(common):
            change = old.index.to_series().isna()
            for col in common:
                if not old[col].equals(new[col]):
                    a1, b1 = old[col].astype("string"), new[col].astype("string")
                    change |= a1.ne(b1).fillna(False) | (a1.isna() != b1.isna())
            if change.any():
                positions = old.index[change][:10]
        if len(new) < len(old) and op["action"] != "Restore original":
            from core.filtering import mask

            action = op["action"]
            if action == "Deduplicate":
                removed = old.duplicated(op["columns"])
            elif action == "Drop missing rows":
                removed = old[op["columns"]].isna().any(axis=1)
            else:
                matched = mask(old, op["filter"])
                removed = ~matched if op["keep"] else matched
            with st.expander("Rows to remove · first 20 matches", expanded=True):
                st.dataframe(display(old.loc[old.index[removed][:20]]))
        a, b = st.columns(2)
        a.caption("Before")
        a.dataframe(display(old.loc[positions]))
        b.caption("After")
        b.dataframe(display(new.loc[positions.intersection(new.index)]))
        if st.button("Confirm and apply", type="primary"):
            commit(d, op, new, p)
            p.touch(f"{op['action']} · {d.name}")
            del st.session_state.pending
            done("Working copy updated")
