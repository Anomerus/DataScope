from copy import deepcopy

import pandas as pd

from analytics.statistics import numeric
from core.dataset_manager import uid
from visualization.charts import chart


def create(p, d, name, source=None):
    if not name.strip():
        raise ValueError("Give your dashboard a name.")
    key = uid()
    board = (
        deepcopy(source)
        if source
        else dict(dataset=d.id, layout=2, filters=[], widgets=[])
    )
    board["name"] = name.strip()
    p.dashboards[key] = board
    p.touch("Created dashboard · " + board["name"])
    return key


def widget_value(df, w):
    t = w["type"]
    if t == "Chart":
        return chart(df, dict(w["config"], title=w["title"]))
    if t == "Table":
        return df[w["columns"]].head(w["limit"])
    if t == "Text":
        return w["text"]
    if t == "Statistics":
        return pd.DataFrame({c: numeric(df[c]) for c in w["columns"]})
    if w["metric"] == "Rows":
        return len(df)
    if w["metric"] not in ("Mean", "Median", "Sum", "Min", "Max"):
        raise ValueError("Unknown measure.")
    s = df[w["column"]]
    return getattr(s, w["metric"].lower())()
