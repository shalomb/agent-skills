"""Behaviour of scripts/list_pipelines.py with a fake HTTP layer."""

import sys

import pytest
from .fakes import FakeResponse

import list_pipelines as lp


def test_get_projects_unwraps_project_envelope(http, cfg, monkeypatch):
    http.add("GET", "/projects?limit=100", FakeResponse([{"project": {"identifier": "a"}}, {"identifier": "b"}]))
    monkeypatch.setattr(lp.requests, "get", http.get)
    assert lp.get_projects(cfg, "org1") == [{"identifier": "a"}, {"identifier": "b"}]


def test_get_projects_error_raises(http, cfg, monkeypatch):
    http.add("GET", "/projects", FakeResponse(status=500, text="bad"))
    monkeypatch.setattr(lp.requests, "get", http.get)
    with pytest.raises(RuntimeError, match="500"):
        lp.get_projects(cfg, "org1")


def test_get_pipelines_returns_empty_on_error_or_non_list(http, cfg, monkeypatch):
    monkeypatch.setattr(lp.requests, "get", http.get)
    http.add("GET", "/projects/bad/", FakeResponse(status=403))
    http.add("GET", "/projects/odd/", FakeResponse({"not": "a list"}))
    assert lp.get_pipelines(cfg, "o", "bad") == []
    assert lp.get_pipelines(cfg, "o", "odd") == []


def test_main_lists_every_project_and_totals(http, cfg, monkeypatch, capsys):
    monkeypatch.setattr(lp.requests, "get", http.get)
    monkeypatch.setattr(lp, "load_harness_config", lambda **kw: cfg)
    http.add("GET", "/projects?limit", FakeResponse([{"identifier": "p1", "name": "One"}, {"identifier": "p2"}]))
    http.add("GET", "/projects/p1/pipelines", FakeResponse([
        {"identifier": "build", "name": "Build"},
        {"identifier": "deploy", "name": "Deploy", "store_type": "REMOTE",
         "git_details": {"repo_name": "repo", "file_path": ".harness/d.yaml"}},
    ]))
    http.add("GET", "/projects/p2/pipelines", FakeResponse([]))
    monkeypatch.setattr(sys, "argv", ["x"])
    lp.main()
    out = capsys.readouterr().out
    assert "Project: One (`p1`)" in out
    assert "[REMOTE -> repo:.harness/d.yaml]" in out
    assert "[INLINE]" in out
    assert "Found 2 total pipelines across 2 project(s)" in out


def test_main_with_project_skips_project_listing(http, cfg, monkeypatch, capsys):
    monkeypatch.setattr(lp.requests, "get", http.get)
    monkeypatch.setattr(lp, "load_harness_config", lambda **kw: cfg)
    http.add("GET", "/projects/only/pipelines", FakeResponse([]))
    monkeypatch.setattr(sys, "argv", ["x", "--project", "only"])
    lp.main()
    assert all("limit=100" not in c["url"] or "/pipelines" in c["url"] for c in http.calls)
    assert "Found 0 total pipelines across 1 project(s)" in capsys.readouterr().out


def test_main_requires_org(monkeypatch, capsys):
    from harness_config import HarnessConfig
    monkeypatch.setattr(lp, "load_harness_config", lambda **kw: HarnessConfig("a", "k"))
    monkeypatch.setattr(sys, "argv", ["x"])
    with pytest.raises(SystemExit) as exc:
        lp.main()
    assert exc.value.code == 1
    assert "Organization identifier is required" in capsys.readouterr().err
