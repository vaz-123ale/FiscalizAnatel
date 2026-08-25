"""Smoke test da página inicial no runtime de testes do Streamlit."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_home_streamlit_renderiza_sem_excecao() -> None:
    app = AppTest.from_file(PROJECT_ROOT / "app/Home.py", default_timeout=20).run()
    assert not app.exception
    assert [title.value for title in app.title] == ["Visão operacional da triagem SCM"]
