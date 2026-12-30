"""Offline tests for skills/terraform-dev/scripts/tf-watcher."""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "tf-watcher"


def _make_executable(path: Path, body: str) -> Path:
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _setup_fake_toolchain(
    bin_dir: Path,
    log_file: Path,
    *,
    timestamps: list[str] | None = None,
    fail_on_terraform_subcommand: str | None = None,
    include_inotifywait: bool = True,
) -> None:
    bin_dir.mkdir(parents=True, exist_ok=True)

    _make_executable(
        bin_dir / "tput",
        f"""#!/bin/bash
if [[ "${{1:-}}" == "bel" ]]; then
  printf 'BELL\\n' >> "{log_file}"
fi
exit 0
""",
    )

    tf_fail_block = ""
    if fail_on_terraform_subcommand:
        tf_fail_block = f"""if [[ "${{1:-}}" == "{fail_on_terraform_subcommand}" ]]; then
  exit 1
fi
"""
    _make_executable(
        bin_dir / "terraform",
        f"""#!/bin/bash
printf 'terraform %s\\n' "$*" >> "{log_file}"
{tf_fail_block}exit 0
""",
    )

    for tool in ("tflint", "tfsec"):
        _make_executable(
            bin_dir / tool,
            f"""#!/bin/bash
printf '{tool}%s\\n' "${{1:+ $*}}" >> "{log_file}"
exit 0
""",
        )

    _make_executable(
        bin_dir / "sudo",
        f"""#!/bin/bash
printf 'sudo %s\\n' "$*" >> "{log_file}"
exit 1
""",
    )

    if include_inotifywait:
        lines = timestamps if timestamps is not None else ["100"]
        emit = "\n".join(f'echo "{ts}"' for ts in lines)
        _make_executable(
            bin_dir / "inotifywait",
            f"""#!/bin/bash
printf 'inotifywait %s\\n' "$*" >> "{log_file}"
{emit}
""",
        )


def _run_watcher(
    args: list[str],
    *,
    cwd: Path,
    bin_dir: Path,
    restrict_path: bool = False,
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if restrict_path:
        # Keep coreutils/bash available while excluding any host inotifywait
        env["PATH"] = f"{bin_dir}:/usr/bin:/bin"
    else:
        env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    return subprocess.run(
        [str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
    )


def test_add_deduplicate_and_remove_rc_actions(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    rc = work / ".tf-watcher.rc"
    rc.write_text("validate\n")

    add_plan = _run_watcher(["plan"], cwd=work, bin_dir=tmp_path / "bin")
    assert add_plan.returncode == 0, add_plan.stderr
    assert "Adding plan to .tf-watcher.rc" in add_plan.stderr
    assert add_plan.stdout.splitlines() == ["plan", "validate"]
    assert rc.read_text().splitlines() == ["plan", "validate"]

    # Adding an already-present action keeps .tf-watcher.rc sorted and unique
    add_dup = _run_watcher(["plan"], cwd=work, bin_dir=tmp_path / "bin")
    assert add_dup.returncode == 0, add_dup.stderr
    assert rc.read_text().splitlines() == ["plan", "validate"]

    # Trailing '-' removes the action
    rm_plan = _run_watcher(["plan-"], cwd=work, bin_dir=tmp_path / "bin")
    assert rm_plan.returncode == 0, rm_plan.stderr
    assert "Removing plan- from .tf-watcher.rc" in rm_plan.stderr
    assert rm_plan.stdout.splitlines() == ["validate"]
    assert rc.read_text().splitlines() == ["validate"]


def test_rc_modification_fails_when_rc_file_missing(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()

    result = _run_watcher(["plan"], cwd=work, bin_dir=tmp_path / "bin")

    assert result.returncode != 0
    assert not (work / ".tf-watcher.rc").exists()


def test_missing_inotifywait_runs_prereqs_installer(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    bin_dir = tmp_path / "bin"
    log_file = tmp_path / "calls.log"
    _setup_fake_toolchain(bin_dir, log_file, include_inotifywait=False)

    # Build a clean PATH directory without host inotifywait, linking only needed builtins/tools
    isolated_bin = tmp_path / "isolated_bin"
    isolated_bin.mkdir()
    for tool in ("tput", "terraform", "tflint", "tfsec", "sudo"):
        os.symlink(bin_dir / tool, isolated_bin / tool)
    for sys_tool in ("bash", "cat", "sort", "mv", "sed", "grep", "date"):
        for directory in ("/usr/bin", "/bin"):
            candidate = Path(directory) / sys_tool
            if candidate.exists():
                os.symlink(candidate, isolated_bin / sys_tool)
                break

    env = dict(os.environ)
    env["PATH"] = str(isolated_bin)
    result = subprocess.run(
        [str(SCRIPT)],
        cwd=work,
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
    )

    assert result.returncode != 0
    assert "Inotify tools not detected. Installing .." in result.stderr
    assert log_file.read_text().splitlines() == ["sudo apt install inotify-tools"]


def test_watch_runs_full_pipeline_without_rc_file(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    bin_dir = tmp_path / "bin"
    log_file = tmp_path / "calls.log"
    _setup_fake_toolchain(bin_dir, log_file, timestamps=["100"])

    result = _run_watcher([], cwd=work, bin_dir=bin_dir)

    assert result.returncode == 0, result.stderr
    lines = log_file.read_text().splitlines()
    assert lines[0].startswith("inotifywait -mr . --exclude _build")
    assert lines[1:] == [
        "terraform fmt -recursive",
        "tflint",
        "tfsec",
        "terraform init -backend=false",
        "terraform validate",
        "terraform plan -compact-warnings",
    ]
    assert "BELL" not in lines


def test_watch_respects_rc_filter_while_always_running_fmt_and_tflint(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    (work / ".tf-watcher.rc").write_text("validate\n")
    bin_dir = tmp_path / "bin"
    log_file = tmp_path / "calls.log"
    _setup_fake_toolchain(bin_dir, log_file, timestamps=["100"])

    result = _run_watcher([], cwd=work, bin_dir=bin_dir)

    assert result.returncode == 0, result.stderr
    lines = log_file.read_text().splitlines()
    assert lines[1:] == [
        "terraform fmt -recursive",
        "tflint",
        "terraform validate",
    ]


def test_watch_skips_plan_and_rings_bell_when_validate_fails(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    bin_dir = tmp_path / "bin"
    log_file = tmp_path / "calls.log"
    _setup_fake_toolchain(
        bin_dir,
        log_file,
        timestamps=["100"],
        fail_on_terraform_subcommand="validate",
    )

    result = _run_watcher([], cwd=work, bin_dir=bin_dir)

    assert result.returncode == 0, result.stderr
    lines = log_file.read_text().splitlines()
    assert lines[1:] == [
        "terraform fmt -recursive",
        "tflint",
        "tfsec",
        "terraform init -backend=false",
        "terraform validate",
        "BELL",
    ]


def test_watch_debounces_stale_timestamps(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    (work / ".tf-watcher.rc").write_text("validate\n")
    bin_dir = tmp_path / "bin"
    log_file = tmp_path / "calls.log"
    # First event (100 > 0) runs and sets current=$(date +%s); second event (100 <= current) is skipped
    _setup_fake_toolchain(bin_dir, log_file, timestamps=["100", "100"])

    result = _run_watcher([], cwd=work, bin_dir=bin_dir)

    assert result.returncode == 0, result.stderr
    lines = log_file.read_text().splitlines()
    assert lines[1:] == [
        "terraform fmt -recursive",
        "tflint",
        "terraform validate",
    ]
