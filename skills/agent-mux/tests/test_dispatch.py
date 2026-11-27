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
