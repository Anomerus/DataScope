import pandas as pd


def safe_cell(value):
    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@"))
        or value.startswith(("\t", "\r", "\n"))
    ):
        return "'" + value
    return value


def spreadsheet(df):
    result = df.copy(deep=False)
    result.columns = [safe_cell(c) for c in df.columns]
    for i, (_, s) in enumerate(df.items()):
        if not pd.api.types.is_numeric_dtype(s):
            result.isetitem(i, s.map(safe_cell))
    return result


def csv_bytes(df):
    return spreadsheet(df).to_csv(index=False).encode("utf-8-sig")
