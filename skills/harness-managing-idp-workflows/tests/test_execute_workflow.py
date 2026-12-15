"""Behaviour of scripts/execute_workflow.py with a fake scaffolder client."""

import logging
import sys

import pytest

import execute_workflow as ew
from harness_idp_client import Task


class FakeClient:
    account_id = "acc"
    base_url = "https://idp.test"

    def __init__(self, final=None, create_error=None, poll_error=None):
        self.final, self.create_error, self.poll_error = final, create_error, poll_error
        self.created = []

    def create_task(self, template_ref, values):
        if self.create_error:
            raise self.create_error
        self.created.append((template_ref, values))
        return Task(id="t1", spec={}, status="processing")

    def poll_task(self, task_id, callback=None, timeout=None):
        if self.poll_error:
            raise self.poll_error
        return self.final


def executor(client):
    ex = ew.WorkflowExecutor.__new__(ew.WorkflowExecutor)
    ex.logger = logging.getLogger("test")
    ex.client = client
    return ex


def test_execute_no_watch_submits_and_returns_true(capsys):
    c = FakeClient()
    assert executor(c).execute("Tpl", {"a": "1"}, watch=False) is True
    assert c.created == [("template:account/Tpl", {"a": "1"})]
    out = capsys.readouterr().out
    assert "Workflow started: t1" in out and "https://idp.test/acc/ui/accounts/acc/idp/tasks/t1" in out


def test_execute_success_prints_output(capsys):
    done = Task(id="t1", spec={"output": {"link": "L"}}, status="completed")
    assert executor(FakeClient(final=done)).execute("Tpl", {"a": "1"}) is True
    out = capsys.readouterr().out
    assert "completed successfully" in out and '"link": "L"' in out


def test_execute_failure_reports_error_message(capsys):
    done = Task(id="t1", spec={"error": {"message": "repo exists"}}, status="failed")
    assert executor(FakeClient(final=done)).execute("Tpl", {"a": "1"}) is False
    out = capsys.readouterr().out
    assert "failed with status: failed" in out and "Error: repo exists" in out


def test_execute_submission_errors_return_false():
    assert executor(FakeClient(create_error=ValueError("bad"))).execute("T", {"a": "1"}) is False
    assert executor(FakeClient(create_error=RuntimeError("x"))).execute("T", {"a": "1"}) is False


def test_timeout_and_poll_errors_return_false(capsys):
    assert executor(FakeClient(poll_error=TimeoutError("slow"))).execute("T", {"a": "1"}, timeout=5) is False
    assert "exceeded 5 second timeout" in capsys.readouterr().out
    assert executor(FakeClient(poll_error=OSError("net"))).execute("T", {"a": "1"}) is False
    assert "Could not monitor" in capsys.readouterr().out


def test_constructor_requires_credentials(monkeypatch):
    monkeypatch.delenv("HARNESS_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("HARNESS_API_KEY", raising=False)
    with pytest.raises(ValueError):
        ew.WorkflowExecutor(logging.getLogger("t"))


def run_main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["x", *args])
    return ew.main()


def test_main_requires_a_parameter(monkeypatch, capsys):
    assert run_main(monkeypatch, "--template", "T") == 1
    assert "At least one parameter" in capsys.readouterr().err


def test_main_rejects_valueless_parameter(monkeypatch, capsys):
    assert run_main(monkeypatch, "--template", "T", "--flag") == 1
    assert "requires a value" in capsys.readouterr().err


def test_main_requires_credentials(monkeypatch):
    monkeypatch.delenv("HARNESS_ACCOUNT_ID", raising=False)
    assert run_main(monkeypatch, "--template", "T", "--a", "1") == 1


def test_main_passes_dynamic_parameters_and_maps_exit_codes(monkeypatch):
    monkeypatch.setenv("HARNESS_ACCOUNT_ID", "acc")
    monkeypatch.setenv("HARNESS_API_KEY", "k")
    seen = {}

    class Fake:
        def __init__(self, logger, base_url=None):
            seen["base_url"] = base_url

        def execute(self, template, parameters, watch, timeout):
            seen.update(template=template, parameters=parameters, watch=watch, timeout=timeout)
            return seen.get("ok", True)

    monkeypatch.setattr(ew, "WorkflowExecutor", Fake)
    rc = run_main(monkeypatch, "--template", "T", "--ws-name", "prod", "--no-watch",
                  "--timeout", "9", "--harness-base-url", "https://x")
    assert rc == 0
    assert seen == {"base_url": "https://x", "template": "T", "parameters": {"ws-name": "prod"},
                    "watch": False, "timeout": 9}
    seen["ok"] = False
    assert run_main(monkeypatch, "--template", "T", "--a", "1") == 1


def test_main_returns_2_on_unexpected_exception(monkeypatch):
    monkeypatch.setenv("HARNESS_ACCOUNT_ID", "acc")
    monkeypatch.setenv("HARNESS_API_KEY", "k")

    def boom(*a, **k):
        raise RuntimeError("kaput")

    monkeypatch.setattr(ew, "WorkflowExecutor", boom)
    assert run_main(monkeypatch, "--template", "T", "--a", "1") == 2
