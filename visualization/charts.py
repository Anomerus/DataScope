import pandas as pd
import plotly.express as px

from analytics.quality import kind
from core.filtering import filter_rows

TYPES = [
    "Bar",
    "Horizontal bar",
    "Line",
    "Area",
    "Pie",
    "Donut",
    "Scatter",
    "Bubble",
    "Histogram",
    "Box",
    "Violin",
    "Heatmap",
    "Correlation heatmap",
    "Time series",
    "Stacked bar",
]
PALETTES = {
    "Scope": ["#6c8cff", "#36c9a0", "#b296ff", "#f0b45c", "#ef6a6a", "#56c5ec"],
    "Ocean": px.colors.qualitative.Safe,
    "Vivid": px.colors.qualitative.Vivid,
    "Pastel": px.colors.qualitative.Pastel,
}
RAW = {"Histogram", "Box", "Violin", "Scatter", "Bubble", "Correlation heatmap"}


def recommend(df, x):
    return {
        "Numeric": ["Histogram", "Scatter", "Box"],
        "Date": ["Time series", "Line", "Area"],
    }.get(kind(df[x]), ["Bar", "Donut", "Stacked bar"])


def chart(df, cfg):
    f = filter_rows(df, cfg.get("filters", []))
    if f.empty:
        raise ValueError("No matching rows.")
    t = cfg["type"]
    x, y, color = cfg["x"], cfg.get("y"), cfg.get("color")
    colors = PALETTES[cfg.get("palette", "Scope")]
    if x not in f or (y and y not in f) or (color and color not in f):
        raise ValueError("A chart column has changed. Rebuild this chart.")
    if color and f[color].nunique() > 60:
        raise ValueError("Use a color group with up to 60 distinct values.")
    if t == "Correlation heatmap":
        cols = cfg["columns"]
        if not 2 <= len(cols) <= 30:
            raise ValueError("Choose 2–30 numeric columns.")
        fig = px.imshow(
            f[cols].corr(min_periods=3),
            text_auto=".2f",
            zmin=-1,
            zmax=1,
            color_continuous_scale=[colors[0], "#252932", colors[1]],
        )
    else:
        data = pd.DataFrame({"X": f[x]})
        if kind(f[x]) in ("Text", "Boolean") and f[x].isna().any():
            data["X"] = f[x].astype("string").fillna("(missing)")
        if y:
            data["Y"] = f[y]
        if color:
            data["Group"] = f[color].astype("string").fillna("(missing)")
        if cfg.get("period") and cfg["period"] != "Exact":
            data["X"] = data.X.dt.to_period(cfg["period"]).dt.to_timestamp()
        agg = cfg.get("agg", "Sum")
        if t not in RAW and agg != "None":
            keys = ["X"] + (["Group"] if color else [])
            grouped = data.groupby(keys, dropna=False, observed=True, sort=False)
            values = grouped.size() if agg == "Count" else grouped.Y.agg(agg.lower())
            data = values.rename("Y").reset_index()
        if len(data) > 50000:
            raise ValueError("Over 50,000 plotted records. Filter or aggregate first.")
        if t in ("Pie", "Donut") and (
            len(data) > 60 or data.Y.min() < 0 or data.Y.sum() <= 0
        ):
            raise ValueError(
                "Choose up to 60 nonnegative slices with a positive total."
            )
        order = cfg.get("sort", "Source")
        if order != "Source":
            data = data.sort_values(
                order[0], ascending=order.endswith("↑"), kind="stable"
            )
        opts = dict(
            data_frame=data,
            x="X",
            color="Group" if color else None,
            color_discrete_sequence=colors,
            labels={
                "X": cfg.get("xlabel") or x,
                "Y": cfg.get("ylabel") or ("Count" if agg == "Count" else y or "Value"),
                "Group": color or "Group",
                "Size": cfg.get("size") or "Size",
            },
        )
        if t == "Histogram":
            fig = px.histogram(**opts)
        elif t in ("Pie", "Donut"):
            opts.pop("x")
            fig = px.pie(
                **opts, names="X", values="Y", hole=0.64 if t == "Donut" else 0
            )
            fig.update_traces(sort=False)
        elif t == "Heatmap":
            if not color or data.X.nunique() * data.Group.nunique() > 10000:
                raise ValueError("Select a group and at most 10,000 grid cells.")
            fig = px.imshow(
                data.pivot(index="Group", columns="X", values="Y"),
                color_continuous_scale=["#222837", colors[0]],
                aspect="auto",
                labels={
                    "x": cfg.get("xlabel") or x,
                    "y": color,
                    "color": cfg.get("ylabel") or y or "Count",
                },
            )
        elif t == "Horizontal bar":
            opts["x"] = "Y"
            fig = px.bar(**opts, y="X", orientation="h", barmode="group")
        elif t == "Bubble":
            data["Size"] = f.loc[data.index, cfg["size"]]
            if data.Size.isna().any() or data.Size.min() < 0 or data.Size.max() <= 0:
                raise ValueError(
                    "Choose nonnegative bubble sizes without missing values."
                )
            fig = px.scatter(**opts, y="Y", size="Size")
        else:
            func = {
                "Bar": px.bar,
                "Stacked bar": px.bar,
                "Line": px.line,
                "Time series": px.line,
                "Area": px.area,
                "Scatter": px.scatter,
                "Box": px.box,
                "Violin": px.violin,
            }[t]
            fig = func(**opts, y="Y")
            if t in ("Bar", "Stacked bar"):
                fig.update_layout(barmode="stack" if t == "Stacked bar" else "group")
    fig.update_layout(
        title=cfg["title"],
        template="plotly_dark",
        height=420,
        margin=dict(l=20, r=25, t=65, b=35),
        paper_bgcolor="#181c23",
        plot_bgcolor="#181c23",
        font_color="#ced6e3",
        showlegend=cfg.get("legend", True),
    )
    fig.update_xaxes(gridcolor="#303642")
    fig.update_yaxes(gridcolor="#303642")
    return fig
