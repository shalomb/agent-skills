"""Behaviour of scripts/provision.sh, run with bash and a stubbed python3 on PATH."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "provision.sh"
BASH = shutil.which("bash")


@pytest.fixture
def stub(tmp_path):
    """A python3 stub that records its argv and stdin instead of calling Harness."""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "python3.log"
    py = bindir / "python3"
    py.write_text(f'#!/bin/sh\necho "ARGS: $*" >> "{log}"\ncat >> "{log}"\nexit "${{STUB_RC:-0}}"\n')
    py.chmod(0o755)
    return bindir, log


def run(stub, *args, creds=True, rc=0):
    bindir, _ = stub
    env = {"PATH": f"{bindir}:/usr/bin:/bin", "STUB_RC": str(rc)}
    if creds:
        env.update(HARNESS_ACCOUNT_ID="acc", HARNESS_API_KEY="k")
    return subprocess.run([BASH, str(SCRIPT), *args], env=env, capture_output=True, text=True)


def test_script_is_valid_bash():
    assert subprocess.run([BASH, "-n", str(SCRIPT)]).returncode == 0


@pytest.mark.parametrize("flag", ["-h", "--help", "help"])
def test_help_exits_zero_without_credentials(stub, flag):
    r = run(stub, flag, creds=False)
    assert r.returncode == 0 and "USAGE:" in r.stdout


def test_no_command_and_unknown_command_fail(stub):
    r = run(stub)
    assert r.returncode == 1 and "No command specified" in r.stderr
    r = run(stub, "bogus")
    assert r.returncode == 1 and "Unknown command: bogus" in r.stderr


@pytest.mark.parametrize("cmd", ["execute", "monitor-task", "get-task-status"])
def test_commands_need_credentials(stub, cmd):
    r = run(stub, cmd, "x", creds=False)
    assert r.returncode == 1 and "HARNESS_ACCOUNT_ID" in r.stderr


@pytest.mark.parametrize("cmd,missing", [("execute", "TEMPLATE"), ("monitor-task", "TASK_ID"),
                                          ("get-task-status", "TASK_ID")])
def test_commands_need_an_argument(stub, cmd, missing):
    r = run(stub, cmd)
    assert r.returncode == 1 and f"requires: {missing}" in r.stderr


def test_execute_delegates_to_execute_workflow(stub):
    r = run(stub, "execute", "MyTpl", "--ws", "prod", "--no-watch")
    assert r.returncode == 0
    args = stub[1].read_text()
    assert "execute_workflow.py --template MyTpl --ws prod --no-watch" in args


def test_execute_propagates_failure_exit_code(stub):
    assert run(stub, "execute", "MyTpl", rc=3).returncode == 3


def test_get_task_status_embeds_task_id_in_inline_python(stub):
    assert run(stub, "get-task-status", "task-42").returncode == 0
    body = stub[1].read_text()
    assert 'client.get_task("task-42")' in body


def test_monitor_task_embeds_task_id_in_inline_python(stub):
    assert run(stub, "monitor-task", "task-7").returncode == 0
    assert 'client.poll_task("task-7"' in stub[1].read_text()
