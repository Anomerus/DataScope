import pandas as pd
import pytest

from cleaning.history import commit, seek
from cleaning.transform import transform
from core.dataset_manager import Dataset


def test_history():
    f = pd.DataFrame({"n": [1.0, None, 1.0], "v": [" hi ", "x", " hi "]})
    d = Dataset("a", f, 12)
    for op in [
        dict(action="Fill missing", column="n", method="Mean"),
        dict(action="Deduplicate", columns=["v"]),
        dict(action="Trim", column="v"),
    ]:
        commit(d, op, transform(d.frame, op, f))
    assert d.frame.v.tolist() == ["hi", "x"] and d.frame.n.tolist() == [1, 1]
    seek(d, 0)
    assert d.frame.equals(f) and pd.isna(f.n[1])
    seek(d, 3)
    assert len(d.frame) == 2
    assert transform(d.frame, dict(action="Restore original"), f).equals(f)


def test_math():
    f = pd.DataFrame({"x": [1, 2], "y": [3, 4]})
    op = dict(action="Calculate", column="x", other="y", method="Multiply", name="z")
    assert transform(f, op, f).z.tolist() == [3, 8]
    with pytest.raises(ValueError):
        transform(f, dict(op, other=None, value=0, method="Divide"), f)


@pytest.mark.parametrize("method,expected", [("Mean", 3), ("Median", 2), ("Mode", 2)])
def test_fill(method, expected):
    f = pd.DataFrame({"n": [2, 2, None, 5]})
    assert (
        transform(f, dict(action="Fill missing", column="n", method=method), f).n[2]
        == expected
    )
