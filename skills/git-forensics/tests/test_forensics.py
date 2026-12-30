"""Offline tests for skills/git-forensics/scripts/forensics.py."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "forensics.py"


def git(
    repo: Path,
    *args: str,
    author_name: str = "Alice Dev",
    author_email: str = "alice@example.com",
    date_iso: str | None = None,
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = author_name
    env["GIT_AUTHOR_EMAIL"] = author_email
    env["GIT_COMMITTER_NAME"] = author_name
    env["GIT_COMMITTER_EMAIL"] = author_email
    if date_iso is not None:
        env["GIT_AUTHOR_DATE"] = date_iso
        env["GIT_COMMITTER_DATE"] = date_iso
    return subprocess.run(
        [
            "git",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
            *args,
        ],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )


def run_forensics(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["COLUMNS"] = "160"
    env["GIT_PAGER"] = "cat"
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH), *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
    )


@pytest.fixture()
def sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")

    now = datetime.now(timezone.utc)
    older = (now - timedelta(days=90)).strftime("%Y-%m-%dT12:00:00+00:00")
    mid = (now - timedelta(days=45)).strftime("%Y-%m-%dT12:00:00+00:00")
    recent = (now - timedelta(days=5)).strftime("%Y-%m-%dT12:00:00+00:00")

    # Commit 1 (oldest): ancient.txt + calc.py + obsolete.txt
    (repo / "ancient.txt").write_text("unchanged since start\n", encoding="utf-8")
    (repo / "obsolete.txt").write_text("to be removed\n", encoding="utf-8")
    (repo / "calc.py").write_text(
        "def compute_total(items):\n    return sum(items)\n", encoding="utf-8"
    )
    git(repo, "add", ".", date_iso=older)
    git(repo, "commit", "-m", "feat: initial modules", author_name="Alice Dev", date_iso=older)

    # Commit 2: modify calc.py (fix) + introduce MAGIC_TOKEN_XYZ
    (repo / "calc.py").write_text(
        "MAGIC_TOKEN_XYZ = 42\n\ndef compute_total(items):\n    return sum(items) + MAGIC_TOKEN_XYZ\n",
        encoding="utf-8",
    )
    git(repo, "add", "calc.py", date_iso=mid)
    git(
        repo,
        "commit",
        "-m",
        "fix: broken total calculation",
        author_name="Bob Builder",
        author_email="bob@example.com",
        date_iso=mid,
    )

    # Commit 3: delete obsolete.txt
    git(repo, "rm", "obsolete.txt", date_iso=mid)
    git(repo, "commit", "-m", "chore: remove obsolete file", author_name="Alice Dev", date_iso=mid)

    # Commit 4 (recent): hotfix on calc.py
    (repo / "calc.py").write_text(
        "MAGIC_TOKEN_XYZ = 42\n\ndef compute_total(items):\n    return sum(x for x in items if x > 0)\n",
        encoding="utf-8",
    )
    git(repo, "add", "calc.py", date_iso=recent)
    git(
        repo,
        "commit",
        "-m",
        "hotfix: prevent negative totals in prod",
        author_name="Alice Dev",
        date_iso=recent,
    )

    return repo


def test_churn_and_bug_hotspots(sample_repo: Path) -> None:
    churn = run_forensics(sample_repo, "churn")
    assert churn.returncode == 0
    assert "High-Churn Files" in churn.stdout
    assert "calc.py" in churn.stdout

    bugs = run_forensics(sample_repo, "bugs")
    assert bugs.returncode == 0
    assert "Bug Hotspots" in bugs.stdout
    assert "calc.py" in bugs.stdout
    assert "ancient.txt" not in bugs.stdout


def test_velocity_and_firefighting(sample_repo: Path, tmp_path: Path) -> None:
    vel = run_forensics(sample_repo, "velocity")
    assert vel.returncode == 0
    assert "Project Velocity" in vel.stdout
    expected_month = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m")
    assert expected_month in vel.stdout

    fire = run_forensics(sample_repo, "fire")
    assert fire.returncode == 0
    assert "hotfix: prevent negative totals in prod" in fire.stdout

    # Clean repo with no firefighting commits
    calm_repo = tmp_path / "calm"
    calm_repo.mkdir()
    git(calm_repo, "init", "-b", "main")
    (calm_repo / "app.py").write_text("print('ok')\n", encoding="utf-8")
    git(calm_repo, "add", "app.py")
    git(calm_repo, "commit", "-m", "feat: steady release")

    calm_fire = run_forensics(calm_repo, "fire")
    assert calm_fire.returncode == 0
    assert "No firefighting patterns found." in calm_fire.stdout


def test_pickaxe_literal_regex_and_miss(sample_repo: Path) -> None:
    lit = run_forensics(sample_repo, "pickaxe", "MAGIC_TOKEN_XYZ")
    assert lit.returncode == 0
    assert "fix: broken total calculation" in lit.stdout

    rx = run_forensics(sample_repo, "pickaxe", "MAGIC_[A-Z]+_XYZ", "--regex")
    assert rx.returncode == 0
    assert "fix: broken total calculation" in rx.stdout

    miss = run_forensics(sample_repo, "pickaxe", "DEFINITELY_NOT_PRESENT_999")
    assert miss.returncode == 0
    assert "No commits found" in miss.stdout


def test_xblame_deleted_trace_and_stale(sample_repo: Path) -> None:
    blame = run_forensics(sample_repo, "xblame", "calc.py")
    assert blame.returncode == 0
    assert "Alice Dev" in blame.stdout
    assert "compute_total" in blame.stdout

    blame_missing = run_forensics(sample_repo, "xblame", "nope.py")
    assert blame_missing.returncode == 0
    assert "Could not blame nope.py" in blame_missing.stdout

    deleted = run_forensics(sample_repo, "deleted", "-n", "5")
    assert deleted.returncode == 0
    assert "obsolete.txt" in deleted.stdout

    traced = run_forensics(sample_repo, "trace", "compute_total", "calc.py")
    assert traced.returncode == 0
    assert "hotfix: prevent negative totals in prod" in traced.stdout
    assert "fix: broken total calculation" in traced.stdout

    stale = run_forensics(sample_repo, "stale", "-n", "1")
    assert stale.returncode == 0
    assert "ancient.txt" in stale.stdout
    assert "calc.py" not in stale.stdout


def test_report_and_bus_and_cli_usage(sample_repo: Path) -> None:
    bus = run_forensics(sample_repo, "bus")
    assert bus.returncode == 0
    assert "Contributor Distribution" in bus.stdout

    report = run_forensics(sample_repo, "report")
    assert report.returncode == 0
    for heading in (
        "High-Churn Files",
        "Contributor Distribution",
        "Bug Hotspots",
        "Project Velocity",
        "Firefighting Patterns",
    ):
        assert heading in report.stdout

    no_cmd = run_forensics(sample_repo)
    assert no_cmd.returncode == 2
    assert "usage:" in no_cmd.stderr.lower()
