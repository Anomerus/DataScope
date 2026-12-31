import json
import sqlite3
from contextlib import contextmanager

from config.settings import HOME


@contextmanager
def connection():
    HOME.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(HOME / "library.sqlite3", timeout=8)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS projects(
            id TEXT PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE NOT NULL,
            version INTEGER NOT NULL, manifest TEXT NOT NULL,
            favorite INTEGER DEFAULT 0, touched TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS frames(
            project TEXT REFERENCES projects(id) ON DELETE CASCADE,
            dataset TEXT, revision TEXT, original BLOB NOT NULL, working BLOB,
            PRIMARY KEY(project,dataset));
        CREATE TABLE IF NOT EXISTS snapshots(
            project TEXT REFERENCES projects(id) ON DELETE CASCADE,
            version INTEGER NOT NULL, name TEXT NOT NULL, manifest TEXT NOT NULL,
            created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(project,version));
        CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        """)
        with db:
            yield db
    finally:
        db.close()


def pref(key, default=None):
    with connection() as db:
        row = db.execute("SELECT value FROM preferences WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default


def store(key, value):
    with connection() as db:
        db.execute(
            "INSERT OR REPLACE INTO preferences VALUES (?,?)", (key, json.dumps(value))
        )


def recent():
    with connection() as db:
        return db.execute(
            "SELECT id,name,favorite,touched,version FROM projects ORDER BY favorite DESC,touched DESC,rowid DESC"
        ).fetchall()


def snapshots(key):
    with connection() as db:
        return db.execute(
            "SELECT version,created FROM snapshots WHERE project=? ORDER BY version DESC",
            (key,),
        ).fetchall()


def favorite(key, value):
    with connection() as db:
        db.execute("UPDATE projects SET favorite=? WHERE id=?", (int(value), key))


def delete(key, version):
    with connection() as db:
        if not db.execute(
            "DELETE FROM projects WHERE id=? AND version=?", (key, version)
        ).rowcount:
            raise ValueError("This project changed. Refresh first.")
        db.execute(
            "DELETE FROM preferences WHERE key='last' AND value=?", (json.dumps(key),)
        )
