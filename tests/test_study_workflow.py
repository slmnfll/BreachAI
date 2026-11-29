import pytest
from evaluation.studies import create_plan, progress
from scenarios.catalog import load
from evaluation.runner import run_experiment
from tests.test_real_model import FakeClient
from utils.experiments import experiments, submit_reading, save_experiment
from utils.studies import save_plan, list_plans


def test_prospective_study_and_two_readers(tmp_path, monkeypatch):
    monkeypatch.setenv("BRECHIA_DB", str(tmp_path / "study.sqlite3"))
    case, client = load()[0], FakeClient()
    plan = create_plan("Study", [case], ["baseline"], "test:local", connection=client.connection_info(), success_criteria="Fidelity")
    save_plan(plan)
    assert progress(list_plans()[0], [])[0]["status"] == "pending"
    record = run_experiment(case, "test:local", "baseline", client=client)
    save_experiment(record)
    assert progress(plan, experiments())[0]["status"] == "completed"
    for slot in ["A", "B"]:
        submit_reading(record["id"], slot, "conforme", "")
    with pytest.raises(ValueError):
        submit_reading(record["id"], "A", "incorrect", "")
    assert len(experiments()[0]["independent_readings"]) == 2
