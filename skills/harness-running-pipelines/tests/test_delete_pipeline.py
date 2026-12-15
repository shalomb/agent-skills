"""Behaviour of scripts/delete_pipeline.py with a fake HTTP layer."""

import sys

import pytest

from .fakes import FakeResponse

import delete_pipeline as dp


def test_delete_calls_endpoint(http, cfg, monkeypatch):
    http.add("DELETE", "/pipeline/api/pipelines/p1", FakeResponse({}))
    monkeypatch.setattr(dp.requests, "delete", http.delete)
    assert dp.delete_pipeline("p1", cfg=cfg) is True
    assert http.calls[0]["url"] == (
        "https://h.test/pipeline/api/pipelines/p1"
        "?accountIdentifier=acc&orgIdentifier=org1&projectIdentifier=proj1"
    )


def test_404_means_already_gone(http, cfg, monkeypatch):
    http.add("DELETE", "p1", FakeResponse(status=404))
    monkeypatch.setattr(dp.requests, "delete", http.delete)
    assert dp.delete_pipeline("p1", cfg=cfg) is False


def test_other_errors_raise(http, cfg, monkeypatch):
    http.add("DELETE", "p1", FakeResponse(status=403, text="denied"))
    monkeypatch.setattr(dp.requests, "delete", http.delete)
    with pytest.raises(RuntimeError, match=r"403.*denied"):
        dp.delete_pipeline("p1", cfg=cfg)


def test_main_404_exits_zero_with_message(http, cfg, monkeypatch, capsys):
    http.add("DELETE", "p1", FakeResponse(status=404))
    monkeypatch.setattr(dp.requests, "delete", http.delete)
    monkeypatch.setattr(dp, "load_harness_config", lambda **kw: cfg)
    monkeypatch.setattr(sys, "argv", ["x", "--pipeline", "p1"])
    dp.main()
    assert "already gone" in capsys.readouterr().out


def test_main_error_exits_1(http, cfg, monkeypatch):
    http.add("DELETE", "p1", FakeResponse(status=500, text="x"))
    monkeypatch.setattr(dp.requests, "delete", http.delete)
    monkeypatch.setattr(dp, "load_harness_config", lambda **kw: cfg)
    monkeypatch.setattr(sys, "argv", ["x", "--pipeline", "p1"])
    with pytest.raises(SystemExit) as e:
        dp.main()
    assert e.value.code == 1
