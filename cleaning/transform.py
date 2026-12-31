import numpy as np
import pandas as pd

from analytics.quality import kind
from core.filtering import mask
from core.validator import validate


def fill(s, method, value=None):
    if method == "Mean":
        value = s.mean()
    elif method == "Median":
        value = s.median()
    elif method == "Mode":
        modes = s.mode()
        if modes.empty:
            raise ValueError("No observed values to use as mode.")
        value = modes.iloc[0]
    elif kind(s) == "Numeric":
        value = float(value)
    elif kind(s) == "Date":
        value = pd.Timestamp(value)
    elif kind(s) == "Boolean":
        value = convert(pd.Series([value]), "Boolean").iloc[0]
    if pd.isna(value):
        raise ValueError("No replacement is available.")
    if isinstance(s.dtype, pd.CategoricalDtype) and value not in s.cat.categories:
        s = s.cat.add_categories([value])
    try:
        return s.fillna(value)
    except TypeError:
        return s.astype("Float64").fillna(value)


def calculate(s, op, other):
    functions = {
        "Add": np.add,
        "Subtract": np.subtract,
        "Multiply": np.multiply,
        "Divide": np.divide,
    }
    unary = {
        "Log": np.log,
        "Square root": np.sqrt,
        "Absolute": np.abs,
        "Square": np.square,
    }
    with np.errstate(all="ignore"):
        result = unary[op](s) if op in unary else functions[op](s, other)
    if (
        not np.isfinite(result.dropna()).all()
        or (result.isna() & s.notna() & pd.notna(other)).any()
    ):
        raise ValueError(
            "Undefined result. Check zeros, negative inputs or very large values."
        )
    return result


def convert(s, target, fmt=None):
    if target == "Text":
        result = s.astype("string")
    elif target == "Date":
        result = pd.to_datetime(s, format=fmt or "mixed", errors="raise")
    elif target == "Boolean":
        result = (
            s.astype("string")
            .str.strip()
            .str.lower()
            .map(
                {
                    "true": True,
                    "false": False,
                    "1": True,
                    "0": False,
                    "yes": True,
                    "no": False,
                }
            )
            .astype("boolean")
        )
    else:
        result = pd.to_numeric(s, errors="raise").astype(
            "Int64" if target == "Integer" else "Float64"
        )
    if (result.isna() & s.notna()).any():
        raise ValueError("Some values could not be converted. Review them first.")
    return result


def transform(df, op, original):
    f = df.copy(deep=False)
    action = op["action"]
    c = op.get("column")
    if action == "Rename":
        f = f.rename(columns={c: op["name"]})
    elif action == "Convert":
        f[c] = convert(f[c], op["target"], op.get("format"))
    elif action == "Restore original":
        f = original.copy(deep=False)
    elif action == "Drop missing rows":
        f = f.dropna(subset=op["columns"])
    elif action == "Drop sparse columns":
        f = f.loc[:, f.isna().mean() * 100 < op["threshold"]]
    elif action == "Fill missing":
        f[c] = fill(f[c], op["method"], op.get("value"))
    elif action == "Deduplicate":
        f = f.drop_duplicates(subset=op["columns"])
    elif action in (
        "Trim",
        "Lowercase",
        "Uppercase",
        "Title case",
        "Replace text",
        "Remove characters",
        "Map labels",
    ):
        s = f[c].astype("string")
        if action == "Replace text":
            s = s.str.replace(op["find"], op["replace"], regex=False)
        elif action == "Remove characters":
            s = s.str.translate(str.maketrans("", "", op["remove"]))
        elif action == "Map labels":
            s = s.replace(op["mapping"])
        else:
            s = getattr(
                s.str,
                {
                    "Trim": "strip",
                    "Lowercase": "lower",
                    "Uppercase": "upper",
                    "Title case": "title",
                }[action],
            )()
        f[c] = s
    elif action == "Format date":
        f[c] = f[c].dt.strftime(op["format"])
    elif action == "Remove columns":
        f = f.drop(columns=op["columns"])
    elif action == "Reorder":
        if set(op["columns"]) != set(f):
            raise ValueError("Include each column once.")
        f = f[op["columns"]]
    elif action == "Split":
        if not op["sep"]:
            raise ValueError("Enter a separator.")
        parts = (
            f[c]
            .astype("string")
            .str.split(op["sep"], n=op["parts"] - 1, expand=True, regex=False)
        )
        parts.columns = [op["name"] + str(i + 1) for i in range(len(parts.columns))]
        f = pd.concat([f, parts], axis=1)
    elif action in ("Merge", "Date component", "Calculate"):
        if op["name"] in f:
            raise ValueError("Choose an unused output name.")
        if action == "Merge":
            cols = op["columns"]
            new = f[cols[0]].astype("string")
            for col in cols[1:]:
                new = new.str.cat(f[col].astype("string"), sep=op["sep"])
        elif action == "Date component":
            if op["part"] not in (
                "year",
                "month",
                "day",
                "quarter",
                "dayofweek",
                "hour",
            ):
                raise ValueError("Unknown date component.")
            new = getattr(f[c].dt, op["part"])
        else:
            other = (
                f[op["other"]].astype(float) if op.get("other") else op.get("value", 0)
            )
            new = calculate(f[c].astype(float), op["method"], other)
        f[op["name"]] = new
    elif action == "Filter rows":
        match = mask(f, op["filter"])
        f = f[match if op["keep"] else ~match]
    else:
        raise ValueError("Unknown transformation")
    return validate(f.reset_index(drop=True))
