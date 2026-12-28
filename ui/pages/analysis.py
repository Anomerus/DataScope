import pandas as pd
import plotly.express as px
import streamlit as st

from analytics.quality import profile
from analytics.statistics import correlate, dates, frequencies, numeric, outliers
from export.tabular import csv_bytes
from ui.components import display, done


def render(p, d):
    df = d.frame
    types = d.memo("quality", profile)["types"]
    nums = [c for c in df if types[c] == "Numeric"]
    cats = [c for c in df if types[c] in ("Text", "Boolean")]
    times = [c for c in df if types[c] == "Date"]
    choices = {
        k: v
        for k, v in {
            "Numerical": nums,
            "Categories": cats,
            "Dates": times,
            "Correlations": nums if len(nums) > 1 else [],
            "Outliers": nums,
        }.items()
        if v
    }
    if not choices or df.empty:
        st.info("Add rows to begin analysis.")
        return
    prior = p.analysis.get(d.id, {})
    modes = list(choices)
    mode = st.radio(
        "Analysis",
        modes,
        index=modes.index(prior["mode"]) if prior.get("mode") in modes else 0,
        horizontal=True,
        label_visibility="collapsed",
    )
    cols = choices[mode]
    previous = prior if prior.get("mode") == mode else {}
    config = {"mode": mode}
    if mode in ("Numerical", "Correlations"):
        selected = st.multiselect(
            "Numeric columns",
            cols,
            [c for c in previous.get("columns", cols[:10]) if c in cols],
            max_selections=30,
        )
        if len(selected) < (2 if mode == "Correlations" else 1):
            st.info("Choose more columns.")
            return
        config["columns"] = selected
    else:
        c = st.selectbox(
            "Column",
            cols,
            index=cols.index(previous["column"])
            if previous.get("column") in cols
            else 0,
        )
        config["column"] = c
        s = df[c]

    def method(options):
        value = st.selectbox(
            "Method", options, index=options.index(previous.get("method", options[0]))
        )
        config["method"] = value
        return value

    with st.container(border=True):
        if mode == "Numerical":
            pct = st.slider(
                "Percentile",
                1,
                99,
                previous.get("percentile", 90),
                help="P90 is the value at or below which about 90% of observations fall.",
            )
            config["percentile"] = pct
            result = pd.DataFrame(
                {
                    col: d.memo(
                        ("numeric", col, pct), lambda f, col=col: numeric(f[col], pct)
                    )
                    for col in selected
                }
            )
            st.dataframe(display(result), height=600)
            st.caption(
                "Missing cells excluded. Standard deviation describes spread in the original units. Q1 to Q3 spans the middle half. Positive skew means a longer upper tail. Mode shows the smallest tied value, blank when every value is unique."
            )
        elif mode == "Categories":
            table = frequencies(s)
            st.metric("Cardinality · distinct nonmissing values", s.nunique())
            st.dataframe(display(table.head(500)))
            st.caption(
                "Most frequent first · up to 500 levels · percentages include missing values."
            )
            st.download_button(
                "Full frequencies",
                lambda: csv_bytes(table.rename_axis("Value").reset_index()),
                "frequencies.csv",
            )
        elif mode == "Dates":
            if s.dropna().empty:
                st.info("No dates recorded.")
                return
            st.write(f"{s.min()} → {s.max()} · {(s.max() - s.min()).days:,} days")
            counts = dates(s, method(["Month", "Day", "Year"]))
            st.plotly_chart(
                px.line(
                    x=counts.index, y=counts.values, labels={"x": "Period", "y": "Rows"}
                )
            )
            st.dataframe(counts.rename("Rows").head(500))
        elif mode == "Correlations":
            how = method(["Pearson", "Spearman"])
            corr = d.memo(
                ("correlation", tuple(selected), how),
                lambda f: correlate(f, selected, how),
            )
            st.plotly_chart(
                px.imshow(
                    corr,
                    zmin=-1,
                    zmax=1,
                    color_continuous_scale=["#ef6a6a", "#232938", "#36c9a0"],
                    text_auto=".2f",
                )
            )
            st.dataframe(corr)
            st.caption(
                "Pearson measures linear association. Spearman compares ranks. Values near ±1 indicate close association. Correlation does not establish causation. Blank pairs have too little data or no variation."
            )
        else:
            name = method(["IQR", "Z-score", "Modified Z-score"])
            default = {"IQR": 1.5, "Z-score": 3.0, "Modified Z-score": 3.5}[name]
            limit = st.number_input(
                "Threshold",
                0.1,
                100.0,
                previous.get("limit", default)
                if previous.get("method") == name
                else default,
                key="threshold" + name,
                help="IQR extends the middle half by this multiplier. Z-scores measure distance from the mean. Modified scores use the median and median absolute deviation.",
            )
            config["limit"] = limit
            try:
                flags = outliers(s, name, limit)
            except ValueError as e:
                st.warning(str(e))
                return
            st.metric("Potential outliers", int(flags.sum()))
            st.caption(
                "Review unusual records in context. No rows are removed. Chart shows up to 10,000 rows per group."
            )
            points = pd.concat([s[~flags].head(10000), s[flags].head(10000)])
            fig = px.scatter(
                x=points.index,
                y=points.values,
                color=flags.loc[points.index].map({True: "Flagged", False: "Other"}),
                color_discrete_map={"Flagged": "#ef6a6a", "Other": "#6c8cff"},
                labels={"x": "Row", "y": c, "color": "Review"},
            )
            st.plotly_chart(fig)
            st.dataframe(df[flags].head(200))
            st.download_button(
                "Export flagged rows", lambda: csv_bytes(df[flags]), "outliers.csv"
            )
    if st.button("Save analysis settings"):
        p.analysis[d.id] = config
        p.touch("Saved analysis · " + mode)
        done("Analysis settings saved")
