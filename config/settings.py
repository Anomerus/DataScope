import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(
    os.environ.get(
        "DATASCOPE_HOME", Path(os.getenv("LOCALAPPDATA", Path.home())) / "DataScope"
    )
)


VERSION = "1.2.0"


class Preferences(BaseModel):
    theme: Literal["Dark", "Light", "Windows"] = "Dark"
    startup: Literal["Last project", "Sample project", "Blank project"] = "Last project"
    page_size: int = Field(default=50, ge=10, le=500)
    decimals: int = Field(default=2, ge=0, le=8)
    decimal: Literal[".", ","] = "."
    date_format: str = "%Y-%m-%d"
    palette: str = "Scope"
    autosave: bool = True
