"""Acceptance tests for skills/justfile-assistant/scripts/generate_justfile.py."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "generate_justfile.py"

scenarios("features/generate_justfile.feature")


@pytest.fixture
def ctx(tmp_path: Path) -> dict:
    return {"project": tmp_path / "proj", "result": None}


@given("an empty temporary project directory")
def empty_project(ctx: dict) -> None:
    ctx["project"].mkdir(parents=True, exist_ok=True)


@given(parsers.parse('a file "{name}" in the project directory'))
def marker_file(ctx: dict, name: str) -> None:
    (ctx["project"] / name).write_text("{}", encoding="utf-8")


@when("I run generate_justfile.py on the project directory")
def run_on_project(ctx: dict) -> None:
    ctx["result"] = subprocess.run(
        [sys.executable, str(SCRIPT), str(ctx["project"])],
        capture_output=True,
        text=True,
        check=False,
    )


@when("I run generate_justfile.py with no arguments")
def run_no_args(ctx: dict) -> None:
    ctx["result"] = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True,
        text=True,
        check=False,
    )


@when("I run generate_justfile.py on a missing directory")
def run_missing_dir(ctx: dict) -> None:
    ctx["result"] = subprocess.run(
        [sys.executable, str(SCRIPT), str(ctx["project"] / "does-not-exist")],
        capture_output=True,
        text=True,
        check=False,
    )


@then(parsers.parse("the command exits with code {code:d}"))
def check_exit(ctx: dict, code: int) -> None:
    res = ctx["result"]
    assert res.returncode == code, f"expected {code}, got {res.returncode}; out={res.stdout}; err={res.stderr}"


@then(parsers.parse('stdout contains "{needle}"'))
def stdout_contains(ctx: dict, needle: str) -> None:
    assert needle in ctx["result"].stdout


@then(parsers.parse('the generated "{name}" contains "{needle}"'))
def generated_contains(ctx: dict, name: str, needle: str) -> None:
    p = ctx["project"] / name
    assert p.is_file(), f"missing {name}"
    assert needle in p.read_text(encoding="utf-8")
