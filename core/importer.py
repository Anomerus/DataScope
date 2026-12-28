import csv
import json
from io import BytesIO, StringIO
from typing import Literal

import pandas as pd
import pyarrow.parquet as pq
from pydantic import BaseModel

from core.validator import check_file, shape, validate


class Options(BaseModel):
    sep: str = "Auto"
    encoding: str = "utf-8-sig"
    header: Literal["Auto", "First row", "No header"] = "Auto"
    decimal: str = "."
    thousands: str | None = None
    missing: list[str] = [""]
    dates: list[str] = []
    day_first: bool = False
    sheet: str | int = 0
    as_text: bool = False


def sheets(name, data):
    check_file(name, data)
    with pd.ExcelFile(BytesIO(data)) as f:
        return f.sheet_names


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Repeated JSON keys are ambiguous.")
    return result


def read(name, data, options=None, notify=lambda fraction, message: None):
    notify(0.05, "Checking file…")
    o = options or Options()
    ext = check_file(name, data)
    notes = []
    if o.thousands == o.decimal:
        raise ValueError("Choose two different number separators.")
    args = dict(
        decimal=o.decimal,
        thousands=o.thousands,
        keep_default_na=False,
        na_values=o.missing,
        dtype=str if o.as_text else None,
    )
    if ext == ".csv":
        raw = data.decode(o.encoding)
        if "\x00" in raw:
            raise ValueError("Check your file encoding. Null characters found.")
        sniffer = csv.Sniffer()
        sep = o.sep
        if sep == "Auto":
            try:
                sep = sniffer.sniff(raw[:8192], delimiters=",;\t|").delimiter
            except csv.Error:
                sep = ","
                notes.append("Delimiter uncertain. Preview uses comma.")
        if len(sep) != 1:
            raise ValueError("Choose a single delimiter.")
        if o.header == "Auto":
            try:
                header = sniffer.has_header(raw[:8192])
            except csv.Error:
                header = False
            notes.append(
                "Header estimate — "
                + ("first row" if header else "no header")
                + ". Check before importing."
            )
        else:
            header = o.header == "First row"
        stream = StringIO(raw, newline="")
        reader = csv.reader(stream, delimiter=sep, strict=True)
        first = next(reader, None)
        if not first:
            raise ValueError("Expected data on the first line.")
        if header and len(set(first)) != len(first):
            raise ValueError("Duplicate column names. Rename them or choose No header.")
        for i, row in enumerate(reader, 2):
            if row and len(row) != len(first):
                raise ValueError(
                    f"Record {i} has {len(row)} fields, expected {len(first)}. Check the delimiter."
                )
            shape(i - int(header), len(first))
            if i % 10000 == 0:
                notify(
                    0.1 + 0.45 * stream.tell() / len(raw), f"Validated {i:,} records"
                )
        notify(0.6, "Parsing columns…")
        stream.seek(0)
        df = pd.read_csv(
            stream,
            sep=sep,
            header=0 if header else None,
            skip_blank_lines=False,
            low_memory=False,
            **args,
        )
        if header and any(not c.strip() for c in first):
            notes.append("Blank headings were named automatically.")
        if not header:
            df.columns = [f"Column {i + 1}" for i in range(len(df.columns))]
        if not o.as_text:
            notes.append(
                "Type inference is on. Import as text to preserve leading zeroes in IDs."
            )
    elif ext in (".xls", ".xlsx"):
        notes.append(
            "Excel uses stored values only. Formulas without cached results may appear blank."
        )
        df = pd.read_excel(
            BytesIO(data), sheet_name=o.sheet, header=None, nrows=500002, **args
        )
        header = o.header == "First row" or (
            o.header == "Auto"
            and len(df) > 1
            and all(isinstance(x, str) for x in df.iloc[0])
        )
        if header:
            if df.empty or df.iloc[0].isna().any():
                raise ValueError(
                    "The heading row has blank cells. Choose No header or supply names."
                )
            df.columns = df.iloc[0].tolist()
            df = df.iloc[1:].reset_index(drop=True).infer_objects()
            if not o.as_text:
                for c in df:
                    if df.columns.is_unique and df[c].dtype == object:
                        try:
                            df[c] = pd.to_numeric(df[c])
                        except (ValueError, TypeError):
                            pass
        else:
            df.columns = [f"Column {i + 1}" for i in range(len(df.columns))]
        notes.append(
            "Using first row as headings." if header else "Keeping first row as data."
        )
    elif ext == ".json":
        obj = json.loads(
            data.decode(o.encoding),
            object_pairs_hook=unique_object,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("Invalid JSON number.")
            ),
        )
        if not isinstance(obj, list) or not all(isinstance(r, dict) for r in obj):
            raise ValueError("Use a JSON array of records.")
        keys = set()
        for row in obj:
            keys.update(row)
            if len(keys) > 500:
                raise ValueError("JSON exceeds 500 distinct fields.")
        shape(len(obj), len(keys))
        df = pd.DataFrame(obj)
        if o.missing:
            df = df.replace(o.missing, pd.NA)
    else:
        f = pq.ParquetFile(BytesIO(data), arrow_extensions_enabled=False)
        shape(f.metadata.num_rows, f.metadata.num_columns)
        if (
            sum(
                f.metadata.row_group(i).total_byte_size for i in range(f.num_row_groups)
            )
            > 256 * 1024**2
        ):
            raise ValueError("Expanded Parquet exceeds 256 MiB.")
        df = f.read().to_pandas(ignore_metadata=True)
        if f.schema_arrow.metadata and b"pandas" in f.schema_arrow.metadata:
            notes.append(
                "Physical columns retained, including any stored index fields."
            )
    notify(0.85, "Checking column types…")
    df.columns = df.columns.map(str)
    validate(df)
    for c in df.select_dtypes(include="object"):
        if (
            df[c]
            .map(
                lambda v: (
                    isinstance(v, (list, dict, tuple, bytes)) or hasattr(v, "__array__")
                )
            )
            .any()
        ):
            raise ValueError(f"{c} contains nested or binary data. Flatten it first.")
        if pd.api.types.infer_dtype(df[c], skipna=True).startswith("mixed"):
            notes.append(f"{c} has mixed types. Values converted to text.")
            df[c] = df[c].astype("string")
    notify(1.0, "Preparing preview…")
    return parse_dates(df.reset_index(drop=True), o), notes


def parse_dates(df, o):
    for c in o.dates:
        if c not in df:
            raise ValueError("Re-select date columns.")
        source = (
            df[c].astype("string") if pd.api.types.is_numeric_dtype(df[c]) else df[c]
        )
        parsed = pd.to_datetime(
            source, errors="coerce", dayfirst=o.day_first, format="mixed"
        )
        if not pd.api.types.is_datetime64_any_dtype(parsed):
            raise ValueError(f"{c} has mixed time zones. Normalize offsets first.")
        if (parsed.isna() & df[c].notna()).any():
            raise ValueError(
                f"Invalid dates in {c}. Import without parsing to inspect."
            )
        df[c] = parsed
    return validate(df)
