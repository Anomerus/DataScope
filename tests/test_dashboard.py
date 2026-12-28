import pandas as pd

from core.dataset_manager import Dataset, Project
from visualization.dashboard import create, widget_value


def test_dashboard():
    p = Project()
    d = Dataset("a", pd.DataFrame({"n": [1, 2]}), 1)
    p.add(d)
    board = p.dashboards[create(p, d, "Test")]
    w = dict(type="KPI", metric="Sum", column="n")
    board["widgets"].append(w)
    copy = p.dashboards[create(p, d, "Copy", board)]
    board["widgets"].clear()
    assert widget_value(d.frame, copy["widgets"][0]) == 3
    d.update(d.frame.iloc[:1])
    assert widget_value(d.frame, w) == 1
