from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

MAX_ROWS = 500_000
MAX_CELLS = 8_000_000
MAX_MEMORY = 256 * 1024**2


def shape(rows, cols):
    if not cols or cols > 500 or rows > MAX_ROWS or rows * cols > MAX_CELLS:
        raise ValueError(
            "Use 1–500 columns, at most 500,000 rows and 8 million cells. Split larger files first."
        )


def validate(df):
    shape(*df.shape)
    if not df.columns.is_unique or any(
        not isinstance(c, str) or not c.strip() or "\0" in c for c in df.columns
    ):
        raise ValueError("Each column needs a unique, nonempty text name.")
    if df.memory_usage(deep=True).sum() > MAX_MEMORY:
        raise ValueError(
            "This table exceeds 256 MiB in memory. Split it before importing."
        )
    return df


def check_file(name, data):
    ext = Path(name).suffix.lower()
    if ext not in (".csv", ".xlsx", ".xls", ".json", ".parquet"):
        raise ValueError("Choose CSV, Excel, JSON or Parquet.")
    if not data or len(data) > 64 * 1024**2:
        raise ValueError("Choose a nonempty file up to 64 MiB.")
    if ext == ".xlsx":
        with ZipFile(BytesIO(data)) as book:
            if sum(f.file_size for f in book.infolist()) > 256 * 1024**2:
                raise ValueError("Expanded workbook exceeds 256 MiB.")
    return ext
