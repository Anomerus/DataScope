import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics.quality import profile, size
from ui.components import display, metric
from ui.navigation import go as navigate
from ui.pages.explorer import open_view
from ui.theme import light

COLORS = {
    "Numeric": "#6c8cff",
    "Text": "#36c9a0",
    "Date": "#b296ff",
    "Boolean": "#f0b45c",
}


def render(p, d):
    df = d.frame
    q = d.memo("quality", profile)
    counts = pd.Series(q["types"]).value_counts()
    nulls = q["nulls"]
    missing = int(nulls.sum())
    dupe = int(q["duplicates"].sum())
    a, b, c, e = st.columns(4)
    for col, args in zip(
        (a, b, c, e),
        [
            (
                "Total rows",
                f"{len(df):,}",
                "table_rows",
                "#89a5ff",
                f"{size(q['memory'])} in memory",
            ),
            (
                "Total columns",
                len(df.columns),
                "view_column",
                "#b296ff",
                f"{counts.get('Numeric', 0)} numeric  ·  {counts.get('Text', 0)} text",
            ),
            (
                "Missing values",
                f"{missing:,}",
                "error",
                "#f0b45c",
                f"{missing / max(df.size, 1):.2%} of all cells",
            ),
            (
                "Duplicate rows",
                f"{dupe:,}",
                "content_copy",
                "#ef8282",
                f"{dupe / max(len(df), 1):.2%} of all rows",
            ),
        ],
        strict=True,
    ):
        with col:
            if args[0] in ("Missing values", "Duplicate rows"):
                with st.container(key="drill" + args[2]):
                    metric(*args)
                    if st.button(
                        "Inspect " + args[0].lower(),
                        width="stretch",
                        help="Show affected rows in Data Explorer",
                    ):
                        open_view(d, {"scope": args[0]})
            else:
                metric(*args)
    left, right = st.columns([1, 1.35])
    with left, st.container(border=True, key="paneltypes"):
        st.subheader("Data types")
        chart = go.Figure(
            go.Pie(
                labels=counts.index,
                values=counts.values,
                hole=0.77,
                sort=False,
                textinfo="none",
                marker=dict(
                    colors=[COLORS[k] for k in counts.index],
                    line=dict(color="#ffffff" if light() else "#181c23", width=3),
                ),
            )
        )
        chart.update_layout(
            height=190,
            margin=dict(t=8, b=8, l=8, r=8),
            paper_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
            annotations=[
                dict(
                    text=f"<b>{len(df.columns)}</b><br><span style='font-size:12px;color:#929baa'>Columns</span>",
                    font=dict(size=25, color="#172339" if light() else "#f1f3f7"),
                    showarrow=False,
                    x=0.5,
                    y=0.5,
                )
            ],
        )
        ring, legend = st.columns([1.2, 1], vertical_alignment="center")
        ring.plotly_chart(chart, theme=None, config={"displayModeBar": False})
        for label, n in counts.items():
            legend.html(
                f'<div class="legend"><span style="background:{COLORS[label]}"></span>{label}<b>{n}</b></div>'
            )
    with right, st.container(border=True, key="panelmissing"):
        st.subheader(
            "Missing by column",
            help="Up to five columns with the highest percentage of missing values.",
        )
        top = nulls[nulls > 0].nlargest(5).sort_values() / max(len(df), 1) * 100
        if len(top):
            fig = go.Figure(
                go.Bar(
                    y=top.index.tolist(),
                    x=top.values,
                    orientation="h",
                    marker_color="#7392ff",
                    width=0.46,
                    text=[f" {v:.2f}%" for v in top],
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="%{y} · %{x:.2f}%<extra></extra>",
                )
            )
            fig.update_layout(
                height=190,
                margin=dict(t=4, l=0, b=25, r=45),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font_color="#334867" if light() else "#bcc6d8",
                xaxis=dict(
                    range=[0, top.max() * 1.14],
                    ticksuffix="%",
                    gridcolor="#e1e7f2" if light() else "#282e38",
                    zeroline=False,
                ),
                yaxis=dict(type="category", automargin=True),
                barcornerradius=5,
            )
            st.plotly_chart(fig, theme=None, config={"displayModeBar": False})
        else:
            st.success("No missing cells found.")
    with st.container(border=True, key="panelhealth"):
        a, b, c = st.columns([1, 3, 1], vertical_alignment="center")
        a.markdown(
            "**Dataset health**",
            help="Heuristic, not a validated statistic. 70% cell completeness + 30% share of rows remaining after deduplication. No score for an empty table.",
        )
        score = q["score"]
        if score is not None:
            b.html(
                f'<div class="health"><strong>{score:g} / 100</strong><div><span style="width:{score}%"></span></div></div>'
            )
        else:
            b.caption("No rows to score")
        if c.button(
            "Review data", icon=":material/cleaning_services:", width="stretch"
        ):
            navigate("Data Cleaning")
    with st.container(border=True, key="panelpreview"):
        a, b = st.columns([4, 1], vertical_alignment="center")
        a.subheader("Dataset preview")
        if b.button(
            "Explore",
            icon=":material/arrow_forward:",
            icon_position="right",
            width="stretch",
        ):
            navigate("Data Explorer")
        st.dataframe(display(df.iloc[:8, :50]), hide_index=True)
        st.caption(
            f"First {min(8, len(df))} rows · up to 50 columns · {size(d.size)} source file"
        )
    with st.expander("Numeric summary"):
        nums = df.select_dtypes("number")
        if len(nums.columns):
            st.dataframe(d.memo("summary", lambda f: nums.describe().T))
        else:
            st.caption("No numeric columns.")
    from analytics.insights import insights

    with st.container(border=True, key="panelinsights"):
        st.subheader("Automatic insights")
        st.caption(
            "All columns checked for missing values and duplicates. Other checks cover the first 12 fields of each type and first date."
        )
        with st.spinner("Looking for patterns…"):
            rows = d.memo("insights", lambda f: insights(f, q))
        if not rows:
            st.caption("No patterns found by these checks.")
        for row in rows:
            with st.expander(
                row["title"] + " · " + ", ".join(row["columns"][:3]).replace("[", r"\[")
            ):
                st.text(row["evidence"])
                st.caption(row["action"])
    st.subheader("Recent activity")
    for item in p.activity[:6]:
        st.text(item)
