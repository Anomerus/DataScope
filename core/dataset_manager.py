from dataclasses import dataclass, field
from uuid import uuid4

import pandas as pd

from core.validator import validate


def uid():
    return uuid4().hex


@dataclass
class Dataset:
    """Hold an immutable input and memoize results for one working revision."""

    frame: pd.DataFrame = field(init=False, repr=False)
    name: str
    original: pd.DataFrame
    size: int
    warnings: list = field(default_factory=list)
    id: str = field(default_factory=uid)
    operations: list = field(default_factory=list)
    cursor: int = 0
    cache: dict = field(default_factory=dict, repr=False)
    revision: str = field(default_factory=uid)

    def __post_init__(self):
        self.frame = validate(self.original).copy(deep=False)

    def memo(self, key, fn):
        if key not in self.cache:
            if len(self.cache) >= 128:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = fn(self.frame)
        return self.cache[key]

    def update(self, frame):
        self.frame = validate(frame)
        self.revision = uid()
        self.cache.clear()


@dataclass
class Project:
    name: str = "Untitled project"
    id: str = field(default_factory=uid)
    datasets: dict = field(default_factory=dict)
    active: str = ""
    charts: dict = field(default_factory=dict)
    dashboards: dict = field(default_factory=dict)
    analysis: dict = field(default_factory=dict)
    activity: list = field(default_factory=list)
    version: int = 0
    dirty: bool = False
    settings: dict = field(default_factory=dict)

    @property
    def current(self):
        return self.datasets.get(self.active)

    def touch(self, event):
        self.activity = ([event] + self.activity)[:100]
        self.dirty = True

    def add(self, d):
        self.datasets[d.id] = d
        self.active = d.id
        self.touch(f"Imported {d.name} · {len(d.frame):,} rows")
