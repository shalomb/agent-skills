"""Behaviour of poll.py: reading the monitor pane and recognising completion."""

import importlib.util
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


poll = load("agy_poll")


def test_read_pane_falls_back_to_tmux_capture(monkeypatch):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        out = "pane text" if cmd[0] == "tmux" else ""
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    monkeypatch.setattr(poll.subprocess, "run", fake_run)
    assert poll.read_pane("s:0.0") == "pane text"
    assert calls[-1][:2] == ["tmux", "capture-pane"]


def test_parse_status_detects_done_and_failed():
    assert poll.parse_status("║  agy Sub-Agent Monitor   ✅ DONE ║")["done"] is True
    failed = poll.parse_status("║  agy Sub-Agent Monitor   ❌ ERROR ║")
    assert failed["done"] is True
    assert failed["failed"] is True


def test_successful_run_that_logged_an_error_is_not_failed(capsys):
    monitor = load("agy_monitor")
    data = monitor.parse_events(str(HERE / "fixtures" / "tool-run.jsonl"))
    data["errors"] = ["Error: transient tool failure"]
    monitor.render(data, "out.jsonl", clear=False)
    status = poll.parse_status(capsys.readouterr().out)
    assert status["done"] is True
    assert status["failed"] is False
