import pandas as pd

from analytics.insights import insights


def test_evidence():
    f = pd.DataFrame(
        {
            "n": range(20),
            "m": range(20),
            "d": pd.date_range("2020", periods=20, freq="MS"),
            "segment": ["a"] * 19 + ["b"],
        }
    )
    rows = insights(f)
    assert {r["title"] for r in rows} >= {
        "Strong association",
        "Monthly pattern",
        "Uneven categories",
    }
    assert all(r["action"] and r["evidence"] and r["columns"] for r in rows)
    assert not insights(f.iloc[:0])
