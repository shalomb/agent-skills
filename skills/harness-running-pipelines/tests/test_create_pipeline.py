"""Behaviour of scripts/create_pipeline.py with a fake HTTP layer."""

import sys

import pytest

from .fakes import FakeResponse

import create_pipeline as cp

YAML = "pipeline:\n  name: P\n  identifier: p1\n"


def test_create_posts_raw_yaml_and_returns_identifier(http, cfg, monkeypatch):
    http.add("POST", "/pipeline/api/pipelines/v2", FakeResponse({"status": "SUCCESS"}))
    monkeypatch.setattr(cp.requests, "post", http.post)
    assert cp.create_pipeline(YAML, cfg=cfg) == "p1"
    call = http.calls[0]
    assert call["url"] == (
        "https://h.test/pipeline/api/pipelines/v2"
        "?accountIdentifier=acc&orgIdentifier=org1&projectIdentifier=proj1"
    )
    assert call["data"] == YAML.encode()
    assert call["headers"]["Content-Type"] == "application/yaml"
    assert call["headers"]["x-api-key"] == "key"


def test_update_puts_to_identifier_url(http, cfg, monkeypatch):
    http.add("PUT", "/pipelines/v2/p1", FakeResponse({}))
    monkeypatch.setattr(cp.requests, "put", http.put)
    assert cp.create_pipeline(YAML, org_id="o2", project_id="pr2", update=True, cfg=cfg) == "p1"
    assert http.calls[0]["url"].startswith("https://h.test/pipeline/api/pipelines/v2/p1?")
    assert "orgIdentifier=o2&projectIdentifier=pr2" in http.calls[0]["url"]


def test_http_error_becomes_runtime_error(http, cfg, monkeypatch):
    http.add("POST", "v2", FakeResponse(status=400, text="bad yaml"))
    monkeypatch.setattr(cp.requests, "post", http.post)
    with pytest.raises(RuntimeError, match=r"400.*bad yaml"):
        cp.create_pipeline(YAML, cfg=cfg)


def test_yaml_without_identifier_is_rejected(cfg):
    with pytest.raises(ValueError, match="identifier"):
        cp.create_pipeline("pipeline:\n  name: x\n", cfg=cfg)


def test_missing_project_is_rejected(cfg):
    cfg.project_id = None
    with pytest.raises(ValueError, match="org_id and project_id"):
        cp.create_pipeline(YAML, cfg=cfg)


def test_main_prints_identifier(http, cfg, monkeypatch, capsys, tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text(YAML)
    http.add("POST", "v2", FakeResponse({}))
    monkeypatch.setattr(cp.requests, "post", http.post)
    monkeypatch.setattr(cp, "load_harness_config", lambda **kw: cfg)
    monkeypatch.setattr(sys, "argv", ["x", "--file", str(f)])
    cp.main()
    assert capsys.readouterr().out.strip() == "p1"


def test_main_exits_1_on_error(http, cfg, monkeypatch, capsys, tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text(YAML)
    http.add("POST", "v2", FakeResponse(status=500, text="boom"))
    monkeypatch.setattr(cp.requests, "post", http.post)
    monkeypatch.setattr(cp, "load_harness_config", lambda **kw: cfg)
    monkeypatch.setattr(sys, "argv", ["x", "--file", str(f)])
    with pytest.raises(SystemExit) as e:
        cp.main()
    assert e.value.code == 1
    assert "boom" in capsys.readouterr().err
