from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.mark.parametrize("address", [None, "0.0.0.0"])
def test_visitors_have_separate_logs_and_no_model_workspace(server_address, tmp_path, monkeypatch, address):
    server_address(address)
    db = tmp_path / "personal.sqlite3"
    monkeypatch.setenv("BRECHIA_DB", str(db))
    first = AppTest.from_file(APP).run()
    second = AppTest.from_file(APP).run()
    for visitor in (first, second):
        assert not visitor.exception
        assert "Expériences avec un modèle" not in visitor.sidebar.radio[0].options
        visitor.sidebar.radio[0].set_value("Laboratoire").run()
        next(b for b in visitor.button if b.label == "Comparer les deux assistants sur ce courriel").click().run()
        assert not visitor.exception
    assert first.session_state["demo_history"][0]["id"] != second.session_state["demo_history"][0]["id"]
    first.sidebar.radio[0].set_value("Tableau de bord").run()
    first.checkbox(key="confirm_reset").check().run()
    next(b for b in first.button if b.label == "Tout supprimer et repartir à zéro").click().run()
    assert not first.exception
    assert first.metric[1].value == "0"
    second.sidebar.radio[0].set_value("Tableau de bord").run()
    assert second.metric[1].value == "1"
    assert not db.exists()
