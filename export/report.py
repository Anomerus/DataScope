import json

import pandas as pd

from analytics.insights import insights
from analytics.quality import profile, size
from analytics.statistics import numeric
from core.filtering import filter_rows
from visualization.charts import chart
from visualization.dashboard import widget_value

SECTIONS = [
    "Project",
    "Overview",
    "Quality",
    "Statistics",
    "Cleaning",
    "Insights",
    "Charts",
    "Dashboard widgets",
]


def blocks(p, d, sections, charts=(), widgets=()):
    df = d.frame
    q = d.memo("quality", profile)
    out = []
    if "Project" in sections:
        out.append(
            (
                "Project",
                f"{p.name}  /  {d.name}  /  {size(d.size)} source  /  {len(p.datasets)} datasets",
            )
        )
    if "Overview" in sections:
        out.append(
            (
                "Dataset overview",
                f"{len(df):,} rows, {len(df.columns)} columns. Working memory {size(q['memory'])}.",
            )
        )
        out.append(
            (
                "Column inventory",
                pd.DataFrame(
                    {
                        "Column": list(df),
                        "Type": list(q["types"].values()),
                        "Missing": q["nulls"].values,
                    }
                ),
            )
        )
    if "Quality" in sections:
        out.append(
            (
                "Data quality",
                f"Health score {q['score'] if q['score'] is not None else 'unavailable'}. Heuristic based on 70% cell completeness and 30% distinct rows. {q['nulls'].sum():,} missing cells. {q['duplicates'].sum():,} repeated rows.",
            )
        )
    if "Statistics" in sections:
        for c, kind in q["types"].items():
            if kind == "Numeric":
                stats = d.memo(("numeric", c, 90), lambda f, c=c: numeric(f[c]))
                out.append(
                    (
                        c,
                        pd.DataFrame(
                            {"Measure": list(stats), "Result": list(stats.values())}
                        ),
                    )
                )
    if "Cleaning" in sections:
        out.append(("Applied transformations", str(d.cursor) + " steps"))
        for i, op in enumerate(d.operations[: d.cursor]):
            out.append((f"{i + 1}. {op['action']}", json.dumps(op, ensure_ascii=False)))
    if "Insights" in sections:
        for row in d.memo("insights", lambda f: insights(f, q)):
            out.append(
                (
                    row["title"],
                    ", ".join(row["columns"][:6])
                    + ". "
                    + row["evidence"]
                    + " "
                    + row["action"],
                )
            )
    if "Charts" in sections:
        for k in charts:
            item = p.charts[k]
            out.append((item["title"], chart(df, item)))
    if "Dashboard widgets" in sections:
        for key, i in widgets:
            board = p.dashboards[key]
            w = board["widgets"][i]
            value = widget_value(filter_rows(df, board["filters"]), w)
            if w["type"] == "Statistics":
                value = value.rename_axis("Statistic").reset_index()
            out.append(
                (
                    board["name"] + " / " + w["title"],
                    str(value) if w["type"] == "KPI" else value,
                )
            )
    return out
