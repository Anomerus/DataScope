import asyncio
import json
from io import BytesIO
from zipfile import ZipFile

import pandas as pd
import pytest

from cleaning.history import commit, seek
from cleaning.transform import transform
from core.dataset_manager import Dataset, Project
from core.desktop import DesktopSession
from core.portable import bundle, unbundle
from core.project_manager import load, save
from database.db import delete, snapshots
from ui.pages.explorer import results


@pytest.mark.parametrize(
    ("tag", "expected"), [("v1.1.0", None), ("v1.2.0", None), ("v1.10.0", "1.10.0")]
)
def test_version_check(monkeypatch, tag, expected):
    from core import updates

    def reply(request, timeout):
        assert (
            request.full_url
            == "https://api.github.com/repos/Anomerus/DataScope/releases/latest"
        )
        assert timeout and request.data is None
        return BytesIO(json.dumps({"tag_name": tag}).encode())

    monkeypatch.setattr(updates, "urlopen", reply)
    assert updates.available_version() == expected


def project():
    p = Project("Revision tests")
    f = pd.DataFrame(
        {
            "n": pd.Series([2, 2, None], dtype="Int64"),
            "city": ["X", "X", "Y"],
            "when": pd.to_datetime(["2025-01-03", "2025-01-03", None]),
        }
    )
    d = Dataset("test", f, 24)
    p.add(d)
    p.charts["one"] = dict(
        dataset=d.id,
        x="city",
        y="n",
        title="city",
        filters=[dict(column="city", condition="Equals", value="city")],
    )
    p.dashboards["one"] = dict(dataset=d.id, widgets=[{"columns": ["city", "n"]}])
    p.settings["views"] = {d.id: {"sample": {"sort": "city", "columns": ["city", "n"]}}}
    return p


def test_portable_and_recovery():
    p = project()
    d = p.current
    key = save(p)
    op = dict(action="Rename", column="city", name="town")
    commit(d, op, transform(d.frame, op, d.original), p)
    assert p.charts["one"]["x"] == "town"
    assert p.charts["one"]["filters"][0] == dict(
        column="town", condition="Equals", value="city"
    )
    assert p.dashboards["one"]["widgets"][0]["columns"] == ["town", "n"]
    assert p.settings["views"][d.id]["sample"]["sort"] == "town"
    save(p)
    old = load(key, 1)
    assert old.id != p.id and not old.version and old.dirty
    assert old.current.frame.equals(d.original)
    assert old.charts["one"]["x"] == "city"
    transfer = unbundle(bundle(p))
    assert transfer.current.frame.equals(d.frame)
    assert transfer.charts == p.charts and transfer.id != p.id
    seek(d, 0, p)
    assert p.charts["one"]["x"] == "city"
    save(p)
    assert load(key, 2).current.frame.equals(transfer.current.frame)
    for _ in range(6):
        save(p)
    assert [row["version"] for row in snapshots(key)] == [8, 7, 6, 5, 4]
    with pytest.raises(ValueError):
        load(key, 1)
    delete(key, p.version)
    assert not snapshots(key)


def test_portable_rejects_bad_data():
    for raw in [b"bad zip", b""]:
        with pytest.raises(ValueError):
            unbundle(raw)
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr(
            "project.json", json.dumps({"name": "test", "project": {"format": 99}})
        )
    with pytest.raises(ValueError):
        unbundle(stream.getvalue())


def test_overview_explorer():
    df = project().current.frame
    view = dict(query="", filters=[], scope="Duplicate rows", sort=None, desc=False)
    assert results(df, view, df.duplicated()).index.tolist() == [1]
    view.update(scope="Missing values")
    assert results(df, view, df.duplicated()).index.tolist() == [2]
    view.update(scope="All rows", sort="city", desc=True)
    assert results(df, view, df.duplicated()).index.tolist() == [2, 0, 1]


@pytest.mark.parametrize("kind", ["http", "websocket"])
def test_desktop_session(kind):
    async def request(cookie, origin):
        events = []

        async def send(event):
            events.append(event)

        async def app(*args):
            events.append("accepted")

        gate = DesktopSession(app, secret="session-key", port=8080)
        scope = dict(
            type=kind,
            headers=[
                (b"host", b"127.0.0.1:8080"),
                (b"cookie", cookie),
                (b"origin", origin),
            ],
        )
        await gate(scope, None, send)
        return events[0]

    def check(value, origin=b"http://127.0.0.1:8080"):
        return asyncio.run(request(b"datascope_session=" + value, origin))

    for blocked in (
        check(b""),
        check(b"expired"),
        check(b"session-key", b"http://outside.invalid"),
    ):
        assert blocked.get("status", blocked.get("code")) in (403, 1008)
    assert check(b"session-key") == "accepted"
