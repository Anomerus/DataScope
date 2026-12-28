from io import BytesIO

import pandas as pd
import pytest

from analytics.quality import profile
from core.importer import Options, read, sheets


def test_csv():
    df, _ = read(
        "x.csv",
        b"price;time\n1,5;2020-04-04\n;2021-01-01",
        Options(sep=";", decimal=",", header="First row", dates=["time"]),
    )
    assert df.price[0] == 1.5 and profile(df)["types"] == {
        "price": "Numeric",
        "time": "Date",
    }
    assert profile(df)["nulls"].sum() == 1


def test_formats():
    f = pd.DataFrame({"Amount ($)": [1, 2], "City": ["B", "A"]})
    x = BytesIO()
    f.to_excel(x, sheet_name="Source", index=False)
    assert sheets("x.xlsx", x.getvalue()) == ["Source"]
    for name, data in [
        ("x.xlsx", x.getvalue()),
        ("x.json", f.to_json(orient="records").encode()),
        ("x.parquet", f.to_parquet(index=False)),
    ]:
        pd.testing.assert_frame_equal(read(name, data)[0], f)


@pytest.mark.parametrize(
    "name,data",
    [
        ("x.csv", b""),
        ("x.csv", b"x,y\na,b,c"),
        ("x.json", b'[{"a":1,"a":2}]'),
        ("x.txt", b"x"),
    ],
)
def test_bad_files(name, data):
    with pytest.raises(ValueError):
        read(name, data)
