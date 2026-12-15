"""Behaviour of scripts/get_pipeline.py with a fake HTTP layer."""

import sys

import pytest
from .fakes import FakeResponse

import get_pipeline as gp


def test_fetch_builds_url_headers_and_git_params(http, cfg, monkeypatch):
    http.add("GET", "/pipelines/build", FakeResponse({"pipeline_yaml": "x"}))
    monkeypatch.setattr(gp.requests, "get", http.get)
    gp.fetch_pipeline("build", connector_ref="c", repo_name="r", branch="main", cfg=cfg)
    call = http.calls[0]
    assert call["url"] == "https://h.test/v1/orgs/org1/projects/proj1/pipelines/build"
    assert call["headers"]["Harness-Account"] == "acc"
    assert call["params"] == {
        "connector_ref": "c", "repo_name": "r", "branch": "main",
        "load_from_fallback_branch": True,
    }


def test_inline_fetch_sends_no_git_params(http, cfg, monkeypatch):
    http.add("GET", "/pipelines/", FakeResponse({}))
    monkeypatch.setattr(gp.requests, "get", http.get)
    gp.fetch_pipeline("p", cfg=cfg)
    assert http.calls[0]["params"] == {}


def test_missing_scope_raises(cfg):
    cfg.project_id = None
    with pytest.raises(ValueError):
        gp.fetch_pipeline("p", cfg=cfg)


def test_http_error_names_pipeline(http, cfg, monkeypatch):
    http.add("GET", "/pipelines/", FakeResponse(status=404, text="nope"))
    monkeypatch.setattr(gp.requests, "get", http.get)
    with pytest.raises(RuntimeError, match=r"'p'.*404"):
        gp.fetch_pipeline("p", cfg=cfg)


def test_main_writes_yaml_to_output_file(http, cfg, monkeypatch, tmp_path, capsys):
    http.add("GET", "/pipelines/", FakeResponse({"pipeline_yaml": "pipeline:\n  identifier: p\n"}))
    monkeypatch.setattr(gp.requests, "get", http.get)
    monkeypatch.setattr(gp, "load_harness_config", lambda **kw: cfg)
    out = tmp_path / "sub" / "p.yaml"
    monkeypatch.setattr(sys, "argv", ["x", "--pipeline", "p", "--output", str(out)])
    gp.main()
    assert out.read_text() == "pipeline:\n  identifier: p\n"
    assert "exported" in capsys.readouterr().out


def test_main_prints_yaml_and_warns_when_absent(http, cfg, monkeypatch, capsys):
    http.add("GET", "/pipelines/", FakeResponse({"pipeline_yaml": "a: 1"}))
    monkeypatch.setattr(gp.requests, "get", http.get)
    monkeypatch.setattr(gp, "load_harness_config", lambda **kw: cfg)
    monkeypatch.setattr(sys, "argv", ["x", "--pipeline", "p"])
    gp.main()
    assert capsys.readouterr().out.strip() == "a: 1"


def test_main_exits_1_without_credentials(monkeypatch, clean_env, capsys):
    monkeypatch.setattr(sys, "argv", ["x", "--pipeline", "p"])
    with pytest.raises(SystemExit) as exc:
        gp.main()
    assert exc.value.code == 1
    assert "Missing required Harness credentials" in capsys.readouterr().err
