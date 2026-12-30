"""Behaviour of agent-mux dispatch.py."""

import subprocess
import sys
from pathlib import Path

DISPATCH = Path(__file__).resolve().parent.parent / "scripts" / "dispatch.py"


def test_cli_starts_and_prints_help():
    out = subprocess.run([sys.executable, str(DISPATCH), "--help"],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert "--runner" in out.stdout


def _load():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dispatch", DISPATCH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_agy_runner_launches_agy_print_mode_with_agy_monitor(tmp_path):
    dispatch = _load()
    prompt = tmp_path / "prompt.md"
    prompt.write_text("do it")
    task = {"id": "AGYTEST-1", "one_liner": "x"}
    script = dispatch.write_launch_script("ralph", task, tmp_path, prompt, runner="agy")
    text = script.read_text()
    script.unlink()
    assert f'agy -p="$(cat {prompt})"' in text
    assert "--output-format stream-json" in text
    assert "--dangerously-skip-permissions" in text
    monitor = text.split("python3 ")[-1].split()[0]
    assert monitor.endswith("headless-sub-agent/scripts/agy_monitor.py")
    assert Path(monitor).is_file()


def test_runner_choices_offer_agy_not_gemini():
    out = subprocess.run([sys.executable, str(DISPATCH), "--help"],
                         capture_output=True, text=True, timeout=30)
    assert "agy" in out.stdout
    assert "gemini" not in out.stdout
