"""Behaviour of scripts/get_template.py with a fake HTTP layer."""

import json
import sys

import pytest

import get_template as gt
from harness_config import HarnessConfig


class Resp:
    def __init__(self, payload=None, status=200, text=""):
        self._p, self.status_code, self.ok, self.text = payload, status, status < 400, text

    def json(self):
        return self._p


TEMPLATE = {
    "metadata": {"name": "svc", "title": "Service", "namespace": "account",
                 "description": "Make a service", "tags": ["a", "b"]},
    "spec": {
        "owner": "team",
        "parameters": [{"title": "Basics", "required": ["name"],
                        "properties": {"name": {"title": "Name", "type": "string"},
                                       "env": {"title": "Env", "type": "string", "enum": ["dev", "prod"]}}}],
        "steps": [{"name": "Create", "action": "harness:create", "input": {"k": "v"}}],
    },
}


@pytest.fixture
def cfg():
    return HarnessConfig(account_id="acc", api_key="key")


@pytest.fixture
def calls(monkeypatch):
    calls = []

    def get(url, headers, timeout):
        calls.append({"url": url, "headers": headers})
        return Resp(TEMPLATE)

    monkeypatch.setattr(gt.requests, "get", get)
    return calls


def test_fetch_template_url_and_key(calls, cfg):
    assert gt.fetch_template("svc", namespace="ns", cfg=cfg) == TEMPLATE
    assert calls[0]["url"] == "https://idp.harness.io/acc/idp/api/catalog/entities/by-name/template/ns/svc"
    assert calls[0]["headers"] == {"x-api-key": "key"}


def test_fetch_template_http_error(monkeypatch, cfg):
    monkeypatch.setattr(gt.requests, "get", lambda *a, **k: Resp(status=404, text="gone"))
    with pytest.raises(RuntimeError, match=r"'svc'.*404"):
        gt.fetch_template("svc", cfg=cfg)


def test_main_json_output(calls, cfg, monkeypatch, capsys):
    monkeypatch.setattr(gt, "load_harness_config", lambda: cfg)
    monkeypatch.setattr(sys, "argv", ["x", "--template", "svc", "--json"])
    gt.main()
    assert json.loads(capsys.readouterr().out) == TEMPLATE


def test_main_human_summary(calls, cfg, monkeypatch, capsys):
    monkeypatch.setattr(gt, "load_harness_config", lambda: cfg)
    monkeypatch.setattr(sys, "argv", ["x", "--template", "svc"])
    gt.main()
    out = capsys.readouterr().out
    assert "Template: Service (`svc`)" in out
    assert "name (required)" in out and "env (optional)" in out
    assert "enum: ['dev', 'prod']" in out
    assert "Create (action: `harness:create`)" in out and "- k: v" in out


def test_main_exits_1_without_credentials(monkeypatch, tmp_path, capsys):
    for k in ("HARNESS_ACCOUNT_ID", "HARNESS_API_KEY", "HARNESS_PROFILE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(gt.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["x", "--template", "svc"])
    with pytest.raises(SystemExit) as exc:
        gt.main()
    assert exc.value.code == 1
    assert "Missing required Harness credentials" in capsys.readouterr().err
