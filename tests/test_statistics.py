import pandas as pd
import pytest

from analytics.statistics import correlate, dates, frequencies, numeric, outliers


def test_stats():
    s = pd.Series([1.0, 2.0, 3.0, None])
    result = numeric(s)
    assert result["Mean"] == 2 and result["Variance"] == 1 and result["IQR"] == 1
    for how in ["Spearman", "Pearson"]:
        assert correlate(pd.DataFrame({"a": s, "b": -s}), ["a", "b"], how).iloc[
            0, 1
        ] == pytest.approx(-1)
    assert frequencies(s).Percent.sum() == 100
    assert (
        dates(pd.Series(pd.to_datetime(["2020-02-02", "2020-01-01"])), "Year").iloc[0]
        == 2
    )


@pytest.mark.parametrize("how", ["IQR", "Z-score", "Modified Z-score"])
def test_flags(how):
    s = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 100, None])
    assert outliers(s, how, 2).loc[11]
    assert not outliers(pd.Series([1, 1]), how, 2).any()
