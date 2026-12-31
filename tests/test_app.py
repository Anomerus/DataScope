from streamlit.testing.v1 import AppTest


def test_navigation(tmp_path, monkeypatch):
    monkeypatch.setenv("DATASCOPE_HOME", str(tmp_path))
    app = AppTest.from_string(
        "from app import desktop_workspace; desktop_workspace()", default_timeout=30
    ).run()
    assert not app.exception and not app.error
    app.button(key="nav8").click().run()
    assert app.session_state.page == "Settings" and not app.exception and not app.error
    app.button(key="nav1").click().run()
    assert app.dataframe and not app.error and not app.exception
    app.button(key="nav2").click().run()
    assert not app.error and not app.exception
    app.button(key="nav3").click().run()
    assert not app.error and not app.exception
    app.button(key="nav4").click().run()
    assert not app.error and not app.exception
    app.button(key="nav5").click().run()
    assert not app.error and not app.exception
    for i in [6, 7]:
        app.button(key=f"nav{i}").click().run()
        assert not app.error and not app.exception
