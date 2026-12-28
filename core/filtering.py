import pandas as pd


def mask(df, spec):
    c = spec["column"]
    s = df[c]
    op = spec["condition"]
    if op == "Missing":
        return s.isna()
    if op == "Present":
        return s.notna()
    if op == "Range":
        return s.between(spec["low"], spec["high"]).fillna(False)
    if op == "Dates":
        return (
            s.dt.strftime("%Y-%m-%d").between(spec["low"], spec["high"]).fillna(False)
        )
    text = s.astype("string")
    if op == "In list":
        return text.isin(spec["values"])
    if op == "Equals":
        return text.eq(spec["value"]).fillna(False)
    return text.str.contains(spec["value"], case=False, regex=False, na=False)


def filter_rows(df, filters, query=""):
    keep = pd.Series(True, index=df.index)
    for spec in filters:
        keep &= mask(df, spec)
    if query:
        found = pd.Series(False, index=df.index)
        for c in df:
            found |= mask(df, dict(column=c, condition="Contains", value=query))
        keep &= found
    return df.loc[keep] if not keep.all() else df
