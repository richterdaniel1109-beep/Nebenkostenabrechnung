from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_startet_ohne_fehler():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception, at.exception


def test_leeres_projekt():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.button[1].click().run()
    assert not at.exception, at.exception
