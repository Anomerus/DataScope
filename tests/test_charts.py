import pandas as pd
import pytest

from visualization.charts import RAW, TYPES, chart


@pytest.mark.parametrize("kind", TYPES)
def test_chart(kind):
    f = pd.DataFrame(
        {
            "cat": ["a", "a", "b"],
            "g": ["x", "y", "x"],
            "n": [1, 2, 3],
            "m": [3, 4, 7],
            "date": pd.date_range("2020", periods=3),
        }
    )
    cfg = dict(
        type=kind,
        title="Test",
        x="date" if kind == "Time series" else "m" if kind in RAW else "cat",
        y="n",
        color="g" if kind in ("Heatmap", "Stacked bar") else None,
        size="m",
        columns=["n", "m"],
    )
    assert chart(f, cfg).data
