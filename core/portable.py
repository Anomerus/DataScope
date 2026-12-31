"""Portable project files use a bounded ZIP, a JSON manifest and Parquet originals."""

import json
from io import BytesIO
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

import pyarrow.parquet as pq

from cleaning.history import seek
from core.dataset_manager import Dataset, Project
from core.project_manager import FORMAT, manifest
from core.validator import MAX_MEMORY, shape

MAX_ARCHIVE = 64 * 1024**2
MAX_MANIFEST = 4 * 1024**2


def bundle(project):
    output = BytesIO()
    metadata = json.dumps(
        {"name": project.name, "project": json.loads(manifest(project))},
        allow_nan=False,
    ).encode()
    if len(metadata) > MAX_MANIFEST:
        raise ValueError("Project metadata exceeds 4 MiB.")
    total = 0
    with ZipFile(output, "w") as archive:
        archive.writestr("project.json", metadata, compress_type=ZIP_DEFLATED)
        for i, dataset in enumerate(project.datasets.values()):
            table = dataset.original.to_parquet(
                index=False, engine="pyarrow", compression="zstd"
            )
            total += expanded(pq.ParquetFile(BytesIO(table)).metadata)
            if total > MAX_MEMORY or len(table) + output.tell() > MAX_ARCHIVE:
                raise ValueError("Project exceeds the portable size limit.")
            archive.writestr(f"{i}.parquet", table)
    if output.tell() > MAX_ARCHIVE:
        raise ValueError("Project exceeds 64 MiB.")
    return output.getvalue()


def expanded(meta):
    return sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups))


def unbundle(raw):
    try:
        if len(raw) > MAX_ARCHIVE:
            raise ValueError("Choose a project up to 64 MiB.")
        with ZipFile(BytesIO(raw)) as archive:
            if (
                archive.getinfo("project.json").file_size > MAX_MANIFEST
                or sum(x.file_size for x in archive.infolist())
                > MAX_ARCHIVE + MAX_MANIFEST
            ):
                raise ValueError("Project contents are too large.")
            info = json.loads(archive.read("project.json"))
            data = info["project"]
            if data.pop("format") != FORMAT:
                raise ValueError("Unsupported project version.")
            datasets = data.pop("datasets")
            if set(data) != {
                "active",
                "charts",
                "dashboards",
                "analysis",
                "activity",
                "settings",
            }:
                raise ValueError("Unexpected project metadata.")
            if len(archive.namelist()) != len(datasets) + 1 or len(datasets) > 500:
                raise ValueError("Unexpected project contents.")
            project = Project(name=info["name"][:100], dirty=True, **data)
            if (
                not isinstance(project.name, str)
                or not isinstance(project.activity, list)
                or not all(
                    isinstance(value, dict)
                    for value in (
                        project.charts,
                        project.dashboards,
                        project.analysis,
                        project.settings,
                    )
                )
            ):
                raise ValueError("Invalid project metadata.")
            total = 0
            for i, meta in enumerate(datasets):
                table = pq.ParquetFile(
                    BytesIO(archive.read(f"{i}.parquet")),
                    arrow_extensions_enabled=False,
                )
                shape(table.metadata.num_rows, table.metadata.num_columns)
                total += expanded(table.metadata)
                if total > MAX_MEMORY:
                    raise ValueError("Expanded project exceeds 256 MiB.")
                expected = meta.pop("types")
                frame = table.read().to_pandas()
                dataset = Dataset(original=frame, **meta)
                if dataset.id in project.datasets or not isinstance(dataset.id, str):
                    raise ValueError("Invalid dataset identifier.")
                if not all(
                    isinstance(op, dict) and isinstance(op.get("action"), str)
                    for op in dataset.operations
                ):
                    raise ValueError("Invalid history.")
                seek(dataset, dataset.cursor)
                if list(dataset.frame) != list(expected):
                    raise ValueError("Project columns do not match its history.")
                project.datasets[dataset.id] = dataset
            if (datasets and project.active not in project.datasets) or (
                not datasets and project.active
            ):
                raise ValueError("Invalid active dataset.")
            for cfg in [*project.charts.values(), *project.dashboards.values()]:
                if cfg["dataset"] not in project.datasets:
                    raise ValueError("Missing linked dataset.")
            return project
    except (
        BadZipFile,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OSError,
        RuntimeError,
    ) as exc:
        raise ValueError("Invalid or incomplete DataScope project.") from exc
