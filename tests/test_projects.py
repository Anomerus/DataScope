import pandas as pd
import pytest

from cleaning.history import commit, seek
from cleaning.transform import transform
from core.dataset_manager import Dataset, Project
from core.project_manager import load, save
from database.db import delete, recent


def test_save():
    f = pd.DataFrame(
        {
            "n": pd.Series([1, None], dtype="Int64"),
            "a b": pd.date_range("2020", periods=2),
        }
    )
    p = Project("One")
    d = Dataset("a", f, 12)
    p.add(d)
    p.charts["one"] = {"title": "T"}
    p.dashboards["x"] = {"widgets": []}
    key = save(p)
    old = load(key)
    op = dict(action="Rename", column="n", name="number")
    commit(d, op, transform(f, op, f))
    save(p)
    assert load(key).current.frame.equals(d.frame)
    with pytest.raises(ValueError):
        save(old)
    with pytest.raises(ValueError):
        save(p, "One", copy=True)
    clone = save(p, "Cloned", copy=True)
    new = load(clone)
    seek(new.current, 0)
    assert new.current.frame.equals(f) and new.charts == p.charts
    delete(clone, new.version)
    assert key in [r["id"] for r in recent()]
