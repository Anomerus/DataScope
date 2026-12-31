import json
import sqlite3

import pyarrow as pa

from cleaning.history import seek
from core.dataset_manager import Dataset, Project, uid
from core.validator import validate
from database.db import connection, store

FORMAT = 1


def pack(df):
    table = pa.Table.from_pandas(df, preserve_index=False)
    buffer = pa.BufferOutputStream()
    with pa.ipc.new_file(
        buffer, table.schema, options=pa.ipc.IpcWriteOptions(compression="zstd")
    ) as writer:
        writer.write_table(table)
    return buffer.getvalue().to_pybytes()


def unpack(data):
    return validate(pa.ipc.open_file(pa.BufferReader(data)).read_all().to_pandas())


def manifest(p):
    data = {
        key: getattr(p, key)
        for key in [
            "active",
            "charts",
            "dashboards",
            "analysis",
            "activity",
            "settings",
        ]
    }
    data["datasets"] = [
        dict(
            id=d.id,
            name=d.name,
            size=d.size,
            warnings=d.warnings,
            operations=d.operations,
            cursor=d.cursor,
            types=d.frame.dtypes.astype(str).to_dict(),
        )
        for d in p.datasets.values()
    ]
    return json.dumps(dict(format=FORMAT, **data), allow_nan=False)


def save(p, name=None, copy=False, remember=True):
    """Atomically update the manifest and changed frames if this revision is current."""
    title = (name if name is not None else p.name).strip()
    if not title or len(title) > 100:
        raise ValueError("Use a project name of 1–100 characters.")
    key = uid() if copy else p.id
    version = 0 if copy else p.version
    body = manifest(p)
    try:
        with connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if version:
                # Original tables never change. A manifest and its replay cursor
                # restore each revision without copying large BLOBs on autosave.
                db.execute(
                    """INSERT INTO snapshots(project,version,name,manifest)
                    SELECT id,version,name,manifest FROM projects WHERE id=? AND version=?""",
                    (key, version),
                )
                db.execute(
                    "DELETE FROM snapshots WHERE project=? AND version<=?",
                    (key, version - 5),
                )
                query = "UPDATE projects SET name=?,version=version+1,manifest=?,touched=CURRENT_TIMESTAMP WHERE id=? AND version=?"
                if not db.execute(query, (title, body, key, version)).rowcount:
                    raise ValueError(
                        "Another session changed or deleted this project. Save as a new project to keep your work."
                    )
            else:
                db.execute(
                    "INSERT INTO projects(id,name,version,manifest) VALUES (?,?,1,?)",
                    (key, title, body),
                )
            for d in p.datasets.values():
                row = db.execute(
                    "SELECT revision FROM frames WHERE project=? AND dataset=?",
                    (key, d.id),
                ).fetchone()
                if row and row[0] == d.revision:
                    continue
                working = pack(d.frame) if d.cursor else None
                if row:
                    db.execute(
                        "UPDATE frames SET revision=?,working=? WHERE project=? AND dataset=?",
                        (d.revision, working, key, d.id),
                    )
                else:
                    db.execute(
                        "INSERT INTO frames VALUES (?,?,?,?,?)",
                        (key, d.id, d.revision, pack(d.original), working),
                    )
            if remember:
                db.execute(
                    "INSERT OR REPLACE INTO preferences VALUES ('last',?)",
                    (json.dumps(key),),
                )
    except sqlite3.IntegrityError as e:
        raise ValueError(
            "This project name already exists. Choose a different name."
        ) from e
    p.name, p.id, p.version, p.dirty = title, key, version + 1, False
    return key


def load(key, snapshot=None):
    with connection() as db:
        db.execute("BEGIN")
        if snapshot is None:
            row = db.execute("SELECT * FROM projects WHERE id=?", (key,)).fetchone()
        else:
            row = db.execute(
                "SELECT * FROM snapshots WHERE project=? AND version=?", (key, snapshot)
            ).fetchone()
        if not row:
            raise ValueError("Project unavailable. Check Project History.")
        data = json.loads(row["manifest"])
        if data.pop("format") != FORMAT:
            raise ValueError("This project requires another DataScope version.")
        datasets = data.pop("datasets")
        p = Project(id=key, name=row["name"], version=row["version"], **data)
        if snapshot is not None:
            p.id, p.version, p.dirty = uid(), 0, True
            p.name = f"{p.name[:75]} · restored v{snapshot}"
        for meta in datasets:
            blob = db.execute(
                "SELECT revision,original,CASE WHEN ? THEN working END AS working FROM frames WHERE project=? AND dataset=?",
                (snapshot is None, key, meta["id"]),
            ).fetchone()
            expected = meta.pop("types")
            if not blob:
                raise ValueError("Incomplete project. Check your local backup.")
            d = Dataset(
                original=unpack(blob["original"]), revision=blob["revision"], **meta
            )
            if snapshot is not None:
                seek(d, d.cursor)
            elif blob["working"] is not None:
                d.frame = unpack(blob["working"])
            if list(d.frame) != list(expected) or not 0 <= d.cursor <= len(
                d.operations
            ):
                raise ValueError("Project metadata mismatch.")
            p.datasets[d.id] = d
    return p


def activate(key):
    p = load(key)
    store("last", key)
    with connection() as db:
        db.execute("UPDATE projects SET touched=CURRENT_TIMESTAMP WHERE id=?", (key,))
    return p
