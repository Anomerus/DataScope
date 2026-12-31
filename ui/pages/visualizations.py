from copy import deepcopy

import streamlit as st

from analytics.quality import profile
from core.dataset_manager import uid
from ui.components import done
from ui.controls import filters
from ui.theme import styled
from visualization.charts import PALETTES, RAW, TYPES, chart, recommend


def show(fig, key):
    st.plotly_chart(
        styled(fig),
        key=key,
        theme=None,
        config={
            "displaylogo": False,
            "toImageButtonOptions": {"format": "png", "scale": 2},
        },
    )
    st.download_button(
        "Download offline HTML",
        lambda: fig.to_html(include_plotlyjs=True),
        "DataScope-chart.html",
        "text/html",
        key="html" + key,
        help="Use the camera in the chart toolbar for PNG.",
    )


def render(p, d):
    df = d.frame
    types = d.memo("quality", profile)["types"]
    nums = [c for c in df if types[c] == "Numeric"]
    dates = [c for c in df if types[c] == "Date"]
    palette = p.settings.get("palette")
    if palette not in PALETTES:
        palette = st.session_state.prefs.palette
    saved = [k for k, v in p.charts.items() if v["dataset"] == d.id]
    new, library = st.tabs(
        ["Chart studio", f"Saved charts · {len(saved)}"], on_change="rerun"
    )
    if new.open:
        studio(p, d, df, nums, dates, types, palette, new)
    else:
        saved_charts(p, df, saved, library)


def studio(p, d, df, nums, dates, types, palette, new):
    with new:
        left, right = st.columns([1, 2.1])
        with left, st.container(border=True, key="panelconfig"):
            t = st.selectbox("Chart type", TYPES)
            if t == "Time series":
                options = dates
            elif t in ("Scatter", "Bubble", "Histogram", "Correlation heatmap"):
                options = nums
            else:
                options = sorted(df, key=lambda c: types[c] != "Text")
            if not options:
                st.info("Convert a column to the required type in Data Cleaning.")
                return
            x = st.selectbox("X axis", options)
            st.caption("Suggested · " + " / ".join(recommend(df, x)))
            agg = (
                st.selectbox(
                    "Aggregate",
                    ["Count"]
                    + (["Sum", "Mean", "Median", "Min", "Max"] if nums else [])
                    + (["None"] if nums and t != "Heatmap" else []),
                    index=1 if nums else 0,
                )
                if t not in RAW
                else "None"
            )
            y = None
            if agg != "Count" and t not in ("Histogram", "Correlation heatmap"):
                if not nums:
                    st.info("Create a numeric column first.")
                    return
                y = st.selectbox(
                    "Y axis",
                    nums,
                    index=nums.index("Revenue") if "Revenue" in nums else 0,
                )
            color = None
            if t not in ("Pie", "Donut", "Correlation heatmap"):
                groups = [c for c in df if c != x]
                color = st.selectbox(
                    "Color group",
                    ([] if t in ("Heatmap", "Stacked bar") else [None]) + groups,
                    format_func=lambda v: v or "Single series",
                )
                if not color and t in ("Heatmap", "Stacked bar"):
                    st.info("Choose another grouping column.")
                    return
            cfg = dict(dataset=d.id, type=t, x=x, y=y, color=color, agg=agg)
            if t == "Bubble":
                cfg["size"] = st.selectbox("Bubble size", nums)
            if t == "Correlation heatmap":
                cfg["columns"] = st.multiselect("Columns", nums, nums[:10])
            if types[x] == "Date":
                cfg["period"] = st.selectbox(
                    "Group dates",
                    ["Exact", "D", "W", "M", "Q", "Y"],
                    format_func=lambda v: {
                        "D": "Day",
                        "W": "Week",
                        "M": "Month",
                        "Q": "Quarter",
                        "Y": "Year",
                    }.get(v, v),
                )
            cfg["sort"] = st.selectbox(
                "Sort",
                ["Source", "X ↑", "X ↓"]
                + (["Y ↑", "Y ↓"] if y or agg == "Count" else []),
                index=int(t == "Time series"),
            )
            cfg["filters"] = filters(df, "chart" + d.revision)
        with right, st.container(border=True, key="panelchart"):
            title = st.text_input(
                "Chart title",
                t
                if t == "Correlation heatmap"
                else f"{y or ('Count' if agg == 'Count' else t)} by {x}",
            )
            cfg["title"] = title.strip() or t
            with st.expander("Appearance"):
                a, b = st.columns(2)
                cfg.update(
                    xlabel=a.text_input("X label"),
                    ylabel=b.text_input("Y label"),
                    palette=a.selectbox(
                        "Palette", list(PALETTES), index=list(PALETTES).index(palette)
                    ),
                    legend=b.checkbox("Show legend", True),
                )
            try:
                fig = chart(df, cfg)
            except (ValueError, TypeError, KeyError) as e:
                st.warning(str(e))
            else:
                show(fig, "live")
                if st.button("Save chart", type="primary", icon=":material/bookmark:"):
                    p.charts[uid()] = cfg
                    p.touch("Saved chart · " + cfg["title"])
                    done("Chart saved to library")


def saved_charts(p, df, saved, library):
    with library:
        if not saved:
            st.info("Save a chart to add it to a dashboard.")
            return
        k = st.selectbox("Chart", saved, format_func=lambda v: p.charts[v]["title"])
        item = p.charts[k]
        try:
            show(chart(df, item), "saved" + k)
        except (ValueError, KeyError, TypeError) as e:
            st.warning(str(e))
        name = st.text_input("Chart name", item["title"], key="name" + k)
        a, b, c = st.columns(3)
        if a.button("Rename", disabled=not name.strip()):
            item["title"] = name.strip()
        elif b.button("Duplicate"):
            p.charts[uid()] = dict(deepcopy(item), title=item["title"] + " copy")
        else:
            with c.popover("Delete"):
                st.caption("Dashboard copies remain available.")
                if not st.button("Confirm deletion", key="deletechart"):
                    return
                del p.charts[k]
        p.touch("Chart library updated")
        done("Changes applied")
