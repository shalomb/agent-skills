"""Acceptance tests for skills/handoff/scripts/handoff.py."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "handoff.py"

scenarios("features/handoff.feature")


@pytest.fixture
def ctx(tmp_path: Path) -> dict:
    return {
        "repo": tmp_path / "demo-repo",
        "cache": tmp_path / "cache",
        "result": None,
        "last_path": None,
    }


def _run_git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _run_handoff(ctx: dict, args: list[str], stdin: str = "") -> None:
    env = {**os.environ, "XDG_CACHE_HOME": str(ctx["cache"])}
    res = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        cwd=ctx["repo"],
        check=False,
    )
    ctx["result"] = res
    if args and args[0] == "write" and res.returncode == 0:
        ctx["last_path"] = Path(res.stdout.strip().splitlines()[-1])


@given("a clean temporary git repository and cache directory")
def temp_repo(ctx: dict) -> None:
    repo = ctx["repo"]
    repo.mkdir(parents=True, exist_ok=True)
    ctx["cache"].mkdir(parents=True, exist_ok=True)
    _run_git(repo, "init", "-b", "main")
    (repo / "README.md").write_text("# demo\n", encoding="utf-8")
    _run_git(repo, "add", "README.md")
    _run_git(
        repo,
        "-c", "user.name=Test",
        "-c", "user.email=test@example.com",
        "-c", "commit.gpgsign=false",
        "commit", "-m", "chore: init",
    )


@when(
    parsers.parse(
        'I run handoff.py write with title "{title}" and todo "{todo}" and skills "{skills}" and body "{body}"'
    )
)
def write_full(ctx: dict, title: str, todo: str, skills: str, body: str) -> None:
    _run_handoff(
        ctx,
        ["write", "--title", title, "--todo", todo, "--skills", skills],
        stdin=body + "\n",
    )


@when(parsers.parse('I run handoff.py write with title "{title}" and todo "{todo}" and body "{body}"'))
def write_with_todo(ctx: dict, title: str, todo: str, body: str) -> None:
    _run_handoff(ctx, ["write", "--title", title, "--todo", todo], stdin=body + "\n")


@when(parsers.parse('I run handoff.py write with title "{title}" and body "{body}"'))
def write_basic(ctx: dict, title: str, body: str) -> None:
    _run_handoff(ctx, ["write", "--title", title], stdin=body + "\n")


@when("I run handoff.py write without a title")
def write_missing_title(ctx: dict) -> None:
    _run_handoff(ctx, ["write"], stdin="body\n")


@when("I run handoff.py load with no arguments")
def load_list(ctx: dict) -> None:
    _run_handoff(ctx, ["load"])


@when(parsers.parse('I run handoff.py load with argument "{arg}"'))
def load_one(ctx: dict, arg: str) -> None:
    _run_handoff(ctx, ["load", arg])


@then(parsers.parse("the command exits with code {code:d}"))
def check_exit_code(ctx: dict, code: int) -> None:
    res = ctx["result"]
    assert res.returncode == code, f"expected {code}, got {res.returncode}; stderr={res.stderr}"


@then("the printed handoff path is inside the cache directory")
def path_in_cache(ctx: dict) -> None:
    path = ctx["last_path"]
    assert path is not None and path.is_file(), f"missing handoff file: {path}"
    assert path.is_relative_to(ctx["cache"] / "agent-skills" / "handoff" / "demo-repo")


@then(parsers.parse('the saved handoff contains "{needle}"'))
def saved_contains(ctx: dict, needle: str) -> None:
    text = ctx["last_path"].read_text(encoding="utf-8")
    assert needle in text, f"{needle!r} not in {text!r}"


@then(parsers.parse('stdout contains "{needle}"'))
def stdout_contains(ctx: dict, needle: str) -> None:
    assert needle in ctx["result"].stdout


@then(parsers.parse('stderr contains "{needle}"'))
def stderr_contains(ctx: dict, needle: str) -> None:
    assert needle in ctx["result"].stderr


@then(parsers.parse('stdout lists "{first}" before "{second}"'))
def stdout_order(ctx: dict, first: str, second: str) -> None:
    out = ctx["result"].stdout
    assert first in out and second in out, f"missing expected entries in {out!r}"
    assert out.index(first) < out.index(second), f"expected {first} before {second} in {out!r}"
