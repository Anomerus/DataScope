from pandas.api import types as t


def kind(s):
    if t.is_datetime64_any_dtype(s):
        return "Date"
    if t.is_bool_dtype(s):
        return "Boolean"
    if t.is_numeric_dtype(s):
        return "Numeric"
    return "Text"


def profile(df):
    types = {c: kind(df[c]) for c in df}
    nulls = df.isna().sum()
    duplicates = df.duplicated()
    complete = 1 - nulls.sum() / max(df.size, 1)
    distinct = 1 - duplicates.sum() / max(len(df), 1)
    return dict(
        types=types,
        nulls=nulls,
        duplicates=duplicates,
        score=round(100 * (0.7 * complete + 0.3 * distinct), 1) if len(df) else None,
        memory=int(df.memory_usage(deep=True).sum()),
    )


def size(n):
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{n / 1024:.1f} KB"
