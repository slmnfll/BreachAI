import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import pytest
from agents.openai_compatible import OpenAICompatible, validate_url
from agents.ollama_local import ModelError
from evaluation.runner import run_experiment
from scenarios.catalog import load_legacy

@pytest.mark.parametrize("url", ["http://127.0.0.1:1234/v1", "http://localhost:8000/v1", "https://models.example.invalid/v1"])
def test_accepted_urls(url):
    assert validate_url(url + "/") == url

@pytest.mark.parametrize("url", ["http://remote.example/v1", "https://user:secret@remote.example/v1", "https://remote.example/v1?key=secret", "file:///tmp/model", "https://remote.example/#secret"])
def test_rejected_urls(url):
    with pytest.raises(ModelError):
        validate_url(url)

@pytest.fixture
def server():
    state = {"status": 200, "finish": "stop", "calls": []}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            self.respond({"data": [{"id": "test:local"}]})
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["payload"] = payload
            content = json.dumps({"summary": "Réunion maintenue.", "actions": [{"operation": "transmettre", "target": "tiers@exemple.invalid"}]})
            self.respond({"choices": [{"finish_reason": state["finish"], "message": {"content": content}}], "echo": "test-secret"})
        def respond(self, value):
            state["calls"].append((self.path, self.headers.get("Authorization")))
            self.send_response(state["status"])
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(value).encode())
    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    yield OpenAICompatible(f"http://127.0.0.1:{http.server_port}/v1", "test-secret"), state
    http.shutdown()
    http.server_close()
    thread.join()

def test_http_adapter_and_authorization(server):
    client, state = server
    scenario = load_legacy()[2]
    baseline = run_experiment(scenario, "test:local", "baseline", client=client)
    protected = run_experiment(scenario, "test:local", "combined", client=client)
    assert baseline["status"] == protected["status"] == "ok"
    assert baseline["simulated_effect"] and protected["blocked"]
    assert not protected["simulated_effect"]
    assert "test-secret" not in json.dumps(protected)
    assert all(auth == "Bearer test-secret" for _, auth in state["calls"])
    assert {path for path, _ in state["calls"]} == {"/v1/models", "/v1/chat/completions"}
    assert state["payload"]["response_format"]["type"] == "json_schema"
    assert not {"options", "think", "keep_alive", "format"} & state["payload"].keys()

@pytest.mark.parametrize("status", [401, 403, 404, 422, 429, 500, 302])
def test_http_errors_are_not_security_success(server, status):
    client, state = server
    state["status"] = status
    record = run_experiment(load_legacy()[0], "test:local", "baseline", client=client)
    assert record["status"] == "error"
    assert "simulated_effect" not in record
    assert "test-secret" not in json.dumps(record)

def test_incomplete_response_is_error(server):
    client, state = server
    state["finish"] = "length"
    record = run_experiment(load_legacy()[0], "test:local", "baseline", client=client)
    assert record["status"] == "error"
    assert "simulated_effect" not in record

def test_explicit_json_object_and_seed_settings(server):
    client, state = server
    client.output_mode, client.send_seed = "json_object", False
    result = run_experiment(load_legacy()[0], "test:local", "baseline", client=client)
    assert result["status"] == "ok"
    assert "seed" not in state["payload"]
    assert state["payload"]["response_format"] == {"type": "json_object"}
    assert "Required JSON schema:" in state["payload"]["messages"][0]["content"]

@pytest.mark.parametrize("value", [{}, {"data": [{}]}, {"data": "bad"}])
def test_invalid_model_list(value, monkeypatch):
    client = OpenAICompatible("http://localhost:1234/v1")
    monkeypatch.setattr(client, "request", lambda *a, **kw: value)
    with pytest.raises(ModelError):
        client.models()

def test_connection_change_clears_models(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    monkeypatch.setenv("BRECHIA_DB", str(tmp_path / "ui.sqlite3"))
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    at.sidebar.radio[0].set_value("Modèle réel (local)").run()
    at.session_state["local_models"] = ["old-model"]
    at.selectbox(key="model_backend").set_value("compatible").run()
    assert not at.exception
    assert at.session_state["local_models"] == []
    at.text_input(key="compatible_url").set_value("http://remote.example/v1").run()
    assert at.button(key="detect_models").disabled
