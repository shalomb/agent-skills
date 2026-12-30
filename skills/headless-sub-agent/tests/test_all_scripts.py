"""CLI smoke tests covering every script in skills/headless-sub-agent/scripts/."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"

ALL_SCRIPTS = [
    "agy_monitor.py",
    "agy_poll.py",
    "claude_monitor.py",
    "claude_poll.py",
    "copilot_monitor.py",
    "copilot_poll.py",
    "pi_monitor.py",
    "pi_poll.py",
]


@pytest.mark.parametrize("script_name", ALL_SCRIPTS)
def test_script_help_exits_zero(script_name: str) -> None:
    script = SCRIPTS_DIR / script_name
    assert script.is_file(), f"missing {script}"
    res = subprocess.run(
        [sys.executable, str(script), "--help"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert res.returncode == 0, f"{script_name} --help failed: {res.stderr}"
