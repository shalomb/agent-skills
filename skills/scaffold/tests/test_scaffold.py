"""Acceptance tests for skills/scaffold/scripts/scaffold.py."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "scaffold.py"

scenarios("features/scaffold.feature")


@pytest.fixture
def ctx(tmp_path: Path) -> dict:
    return {"target": tmp_path / "repo", "result": None}


@given("an empty target repository directory")
def empty_target(ctx: dict) -> None:
    ctx["target"].mkdir(parents=True, exist_ok=True)


@given(parsers.parse('an existing file "{rel}" with content "{content}"'))
def existing_file(ctx: dict, rel: str, content: str) -> None:
    p = ctx["target"] / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def _run_scaffold(ctx: dict, extra_args: list[str]) -> None:
    cmd = [sys.executable, str(SCRIPT), "--target", str(ctx["target"]), *extra_args]
    ctx["result"] = subprocess.run(cmd, capture_output=True, text=True, check=False)


@when(parsers.parse('I run scaffold.py with level "{level}" and name "{name}"'))
def run_basic(ctx: dict, level: str, name: str) -> None:
    _run_scaffold(ctx, ["--level", level, "--name", name])


@when(parsers.parse('I run scaffold.py with level "{level}" and name "{name}" and role "{role}"'))
def run_with_role(ctx: dict, level: str, name: str, role: str) -> None:
    _run_scaffold(ctx, ["--level", level, "--name", name, "--role", role])


@when(parsers.parse('I run scaffold.py with level "{level}" and name "{name}" and flag "{flag}"'))
def run_with_flag(ctx: dict, level: str, name: str, flag: str) -> None:
    _run_scaffold(ctx, ["--level", level, "--name", name, flag])


@when(parsers.parse('I run scaffold.py with level "{level}" and name "{name}" and flag "{flag}" and role "{role}"'))
def run_with_flag_and_role(ctx: dict, level: str, name: str, flag: str, role: str) -> None:
    _run_scaffold(ctx, ["--level", level, "--name", name, flag, "--role", role])


@then(parsers.parse("the command exits with code {code:d}"))
def check_exit_code(ctx: dict, code: int) -> None:
    res = ctx["result"]
    assert res.returncode == code, f"expected {code}, got {res.returncode}; stderr={res.stderr}"


@then(parsers.parse('the file "{rel}" exists and contains \'{needle}\''))
def file_contains(ctx: dict, rel: str, needle: str) -> None:
    p = ctx["target"] / rel
    assert p.is_file(), f"missing file {rel}"
    assert needle in p.read_text(encoding="utf-8"), f"{needle!r} not in {rel}"


@then(parsers.parse('the file "{rel}" exists'))
def file_exists(ctx: dict, rel: str) -> None:
    assert (ctx["target"] / rel).is_file(), f"missing file {rel}"


@then(parsers.parse('the file "{rel}" does not exist'))
def file_missing(ctx: dict, rel: str) -> None:
    assert not (ctx["target"] / rel).exists(), f"unexpected file {rel}"


@then(parsers.parse('the directory "{rel}" exists'))
def dir_exists(ctx: dict, rel: str) -> None:
    assert (ctx["target"] / rel).is_dir(), f"missing directory {rel}"


@then(parsers.parse('the file "{rel}" still has content "{content}"'))
def file_exact_content(ctx: dict, rel: str, content: str) -> None:
    assert (ctx["target"] / rel).read_text(encoding="utf-8") == content


@then(parsers.parse('stdout contains "{needle}"'))
def stdout_contains(ctx: dict, needle: str) -> None:
    assert needle in ctx["result"].stdout
