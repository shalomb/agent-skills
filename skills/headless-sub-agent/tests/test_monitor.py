"""Behaviour of monitor.parse_events against real `agy -p --output-format stream-json` captures.

Fixtures were recorded from agy 1.5.18:
- tool-run.jsonl: a turn that wrote a.txt and ran `cat a.txt` (success).
- bad-model.jsonl: `--model nope-model` with stderr merged (plain-text error + ERROR result).
"""

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


monitor = load("agy_monitor")


def test_successful_run_is_done_with_success_status():
    data = monitor.parse_events(str(FIXTURES / "tool-run.jsonl"))
    assert data["is_done"] is True
    assert data["status"] == "SUCCESS"


def test_reports_conversation_and_model_from_init():
    data = monitor.parse_events(str(FIXTURES / "tool-run.jsonl"))
    assert data["session_id"] == "919b6fbb"
    assert data["model"] == "gemini-4-carbon-low"


def test_counts_each_tool_call_once_not_per_state_update():
    data = monitor.parse_events(str(FIXTURES / "tool-run.jsonl"))
    assert data["tool_count"] == 2
    assert ("shell", "cat a.txt") in data["tools"]


def test_lists_files_written():
    data = monitor.parse_events(str(FIXTURES / "tool-run.jsonl"))
    assert data["edits"] == ["a.txt"]


def test_final_response_and_usage_come_from_result():
    data = monitor.parse_events(str(FIXTURES / "tool-run.jsonl"))
    assert "hi" in data["last_text"]
    assert data["stats"]["output_tokens"] > 0


def test_bad_model_run_is_done_with_error_and_message():
    data = monitor.parse_events(str(FIXTURES / "bad-model.jsonl"))
    assert data["is_done"] is True
    assert data["status"] == "ERROR"
    assert any("invalid model selection" in e for e in data["errors"])


def test_unfinished_stream_is_running(tmp_path):
    partial = tmp_path / "partial.jsonl"
    lines = (FIXTURES / "tool-run.jsonl").read_text().splitlines()[:4]
    partial.write_text("\n".join(lines) + "\n")
    data = monitor.parse_events(str(partial))
    assert data["is_done"] is False
