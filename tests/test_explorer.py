import pandas as pd

from cleaning.transform import transform
from core.filtering import filter_rows


def test_filter_and_edit():
    f = pd.DataFrame({"n / $": ["2", "4", None], " town ": ["North", "NORTH", "East"]})
    g = transform(f, dict(action="Convert", column="n / $", target="Integer"), f)
    assert filter_rows(
        g, [dict(column="n / $", condition="Range", low=3, high=5)], "north"
    ).index.tolist() == [1]
    assert f.iloc[0, 0] == "2"
