"""Behaviour of scripts/execute_pipeline.py with a fake HTTP layer."""

import json
import sys

import pytest

from .fakes import FakeResponse

import execute_pipeline as ep


def test_trigger_posts_inputs_to_execute_endpoint(http, cfg, monkeypatch):
    http.add("POST", "/pipeline/execute/build", FakeResponse({"status": "SUCCESS"}))
    monkeypatch.setattr(ep.requests, "post", http.post)
    out = ep.trigger_pipeline("build", None, None, inputs={"a": 1}, cfg=cfg)
    call = http.calls[0]
    assert out == {"status": "SUCCESS"}
    assert call["url"] == (
        "https://h.test/gateway/pipeline/api/pipeline/execute/build"
        "?accountIdentifier=acc&orgIdentifier=org1&projectIdentifier=proj1"
    )
    assert call["json"] == {"a": 1}
    assert call["headers"]["x-api-key"] == "key"


def test_explicit_org_and_project_override_config(http, cfg, monkeypatch):
    http.add("POST", "execute", FakeResponse({}))
    monkeypatch.setattr(ep.requests, "post", http.post)
    ep.trigger_pipeline("p", "o2", "p2", cfg=cfg)
    assert "orgIdentifier=o2&projectIdentifier=p2" in http.calls[0]["url"]
    assert http.calls[0]["json"] == {}


def test_missing_org_or_project_is_rejected(cfg):
    cfg.org_id = None
    with pytest.raises(ValueError, match="org_id and project_id"):
        ep.trigger_pipeline("p", None, "proj", cfg=cfg)


def test_http_error_becomes_runtime_error(http, cfg, monkeypatch):
    http.add("POST", "execute", FakeResponse(status=403, text="denied"))
    monkeypatch.setattr(ep.requests, "post", http.post)
    with pytest.raises(RuntimeError, match=r"403.*denied"):
        ep.trigger_pipeline("p", None, None, cfg=cfg)


def test_main_prints_result_and_reads_input_file(http, cfg, monkeypatch, capsys, tmp_path):
    inputs = tmp_path / "in.yaml"
    inputs.write_text("branch: main\n")
    http.add("POST", "execute", FakeResponse({"id": "run1"}))
    monkeypatch.setattr(ep.requests, "post", http.post)
    monkeypatch.setattr(ep, "load_harness_config", lambda **kw: cfg)
    monkeypatch.setattr(sys, "argv", ["x", "--pipeline", "build", "--inputs", str(inputs)])
    ep.main()
    out = capsys.readouterr().out
    assert json.loads(out[out.index("{"):]) == {"id": "run1"}
    assert http.calls[0]["json"] == {"branch": "main"}


def test_main_exits_1_on_failure(monkeypatch, capsys, clean_env):
    monkeypatch.setattr(sys, "argv", ["x", "--pipeline", "build"])
    with pytest.raises(SystemExit) as exc:
        ep.main()
    assert exc.value.code == 1
    assert "Execution failed" in capsys.readouterr().err
