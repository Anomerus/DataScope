from io import BytesIO

import pandas as pd
import pytest

from analytics.quality import profile
from cleaning.history import commit, seek
from cleaning.transform import transform
from core.dataset_manager import Dataset, Project
from core.importer import Options, read
from core.project_manager import load, save
from core.validator import shape


def test_empty_and_mixed():
    df, _ = read("empty.csv", b"A,B\n", Options(header="First row"))
    assert df.empty and profile(df)["score"] is None
    df, notes = read("mixed.json", b'[{"a/b":1},{"a/b":"ok"}]')
    assert df["a/b"].tolist() == ["1", "ok"] and notes
    with pytest.raises(ValueError):
        read("bad.json", b'[{"x":[1,2]}]')
    with pytest.raises(ValueError):
        read(
            "bad.csv", b"a,b\n2024-02-31,1\n", Options(header="First row", dates=["a"])
        )


def test_large_and_cache():
    data = b"key,value\n" + b"1,100\n" * 150000
    f, _ = read("large.csv", data, Options(header="First row"))
    d = Dataset("large", f, len(data))
    q = d.memo("quality", profile)
    assert q["duplicates"].sum() == 149999
    assert d.memo("quality", profile) is q
    d.update(f.iloc[:1])
    assert not d.memo("quality", profile)["duplicates"].any()
    with pytest.raises(ValueError):
        shape(500001, 2)
    with pytest.raises(ValueError):
        shape(200000, 50)


def test_replay_chain():
    f = pd.DataFrame(
        {
            "n": [1.0, None, 3.0],
            "City": ["  St Mary ", "St Jane", "Boston"],
            "date": pd.date_range("2020", periods=3),
        }
    )
    d = Dataset("test", f, 0)
    ops = [
        dict(action="Trim", column="City"),
        dict(action="Split", column="City", sep=" ", name="part", parts=2),
        dict(action="Merge", columns=["part1", "part2"], name="place", sep="-"),
        dict(action="Map labels", column="place", mapping={"St-Mary": "Saint Mary"}),
        dict(action="Date component", column="date", part="month", name="Month"),
        dict(
            action="Filter rows",
            keep=False,
            filter=dict(column="n", condition="Missing"),
        ),
        dict(action="Drop sparse columns", threshold=50),
        dict(action="Reorder", columns=["City", "date", "Month", "n", "part1"]),
        dict(action="Remove columns", columns=["n"]),
    ]
    for op in ops:
        commit(d, op, transform(d.frame, op, d.original))
    assert d.frame.City.tolist() == ["St Mary", "Boston"]
    seek(d, 0)
    assert d.frame.equals(f)
    seek(d, len(ops))
    assert d.frame.Month.tolist() == [1, 1]
    seek(d, 1)
    op = dict(action="Restore original")
    commit(d, op, transform(d.frame, op, f))
    assert d.cursor == len(d.operations) == 2
    assert f.City[0] == "  St Mary "


def test_unusual_columns():
    f = pd.DataFrame(
        {
            "東京 / a": pd.Series([1, None], dtype="Int64"),
            "=SUM()": ["", None],
            "% discount": [0.1, 0.2],
        }
    )
    p = Project("Unicode")
    p.add(Dataset("demo", f, 10))
    pd.testing.assert_frame_equal(load(save(p)).current.frame, f)


def test_no_formula_evaluation():
    from openpyxl import Workbook

    wb = Workbook()
    wb.active.append(["Label", "Value"])
    wb.active.append(["x", "=1+1"])
    wb.active.append(["y", 3])
    stream = BytesIO()
    wb.save(stream)
    f, notes = read("data.xlsx", stream.getvalue())
    assert pd.isna(f.Value.iloc[0]) and notes


def test_xls():
    from config.settings import ROOT

    df, _ = read("data.xls", (ROOT / "sample_data/legacy.xls").read_bytes())
    assert df.Example.iloc[0] == 45
