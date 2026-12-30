"""Tests for skills/justfile-assistant/scripts/discover_ladder.py."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "discover_ladder.py"


def test_discover_ladder_json_empty_dir(tmp_path: Path) -> None:
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "--json"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data["task_runner"] is None
    assert data["language"] is None
    assert data["rungs"] == []


def test_discover_ladder_detects_python_and_makefile(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")
    (tmp_path / "Makefile").write_text(
        ".PHONY: test test-lint test-unit\n"
        "test:\n\t@true\n"
        "test-lint:\n\t@true\n"
        "test-unit:\n\t@true\n",
        encoding="utf-8",
    )
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "--json"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data["task_runner"] == "Makefile"
    assert data["language"] == "python"
    assert "test" in data["orchestrators"]
    assert data["rungs"] == ["test-lint", "test-unit"]
