"""Offline tests for skills/targetprocess/scripts/describe-team.sh."""

from __future__ import annotations

import json
import os
import stat
import subprocess
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "describe-team.sh"


def _write_fake_tpcli(
    bin_dir: Path,
    *,
    team: dict,
    features: list[dict],
    stories: list[dict],
    bugs: list[dict],
    tasks: list[dict],
    log_file: Path,
    name: str = "tpcli",
) -> Path:
    fixtures_dir = bin_dir / "_fixtures"
    fixtures_dir.mkdir(parents=True, exist_ok=True)
    (fixtures_dir / "team.json").write_text(json.dumps(team))
    (fixtures_dir / "features.json").write_text(json.dumps(features))
    (fixtures_dir / "stories.json").write_text(json.dumps(stories))
    (fixtures_dir / "bugs.json").write_text(json.dumps(bugs))
    (fixtures_dir / "tasks.json").write_text(json.dumps(tasks))

    script = bin_dir / name
    script.write_text(
        f"""#!/bin/bash
printf '%s|%s|%s\\n' "${{TP_URL:-}}" "${{TP_TOKEN:-}}" "$*" >> "{log_file}"
case "$1 $2" in
  "get Teams")
    cat "{fixtures_dir}/team.json"
    ;;
  "list Features")
    cat "{fixtures_dir}/features.json"
    ;;
  "list UserStories")
    cat "{fixtures_dir}/stories.json"
    ;;
  "list Bugs")
    cat "{fixtures_dir}/bugs.json"
    ;;
  "list Tasks")
    cat "{fixtures_dir}/tasks.json"
    ;;
  *)
    echo "unexpected tpcli args: $*" >&2
    exit 2
    ;;
esac
"""
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return script


def _run_describe_team(
    args: list[str],
    *,
    bin_dir: Path,
    env_overrides: dict[str, str | None],
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    for key in ("TP_TOKEN", "TP_URL", "TPCLI"):
        env.pop(key, None)
    for key, val in env_overrides.items():
        if val is None:
            env.pop(key, None)
        else:
            env[key] = val
    return subprocess.run(
        [str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
    )


def test_missing_tp_token_exits_nonzero_without_calling_tpcli(tmp_path: Path) -> None:
    log_file = tmp_path / "tpcli.log"
    _write_fake_tpcli(
        tmp_path,
        team={},
        features=[],
        stories=[],
        bugs=[],
        tasks=[],
        log_file=log_file,
    )

    result = _run_describe_team(["1001"], bin_dir=tmp_path, env_overrides={})

    assert result.returncode == 1
    assert "Error: TP_TOKEN environment variable not set" in result.stdout
    assert not log_file.exists()


def test_happy_path_renders_full_team_profile_and_summaries(tmp_path: Path) -> None:
    log_file = tmp_path / "tpcli.log"
    team = {
        "Name": "Platform Engineering",
        "Owner": {"FirstName": "Alice"},
        "IsActive": True,
        "AgileReleaseTrain": {"Name": "Core ART"},
        "CustomFields": [
            {"Name": "People Count", "Value": 8},
            {"Name": "JIRA Project Key", "Value": "PLAT"},
        ],
    }
    features = [
        {
            "Id": 2000 + i,
            "Name": f"Feature {i}",
            "EntityState": {"Name": "In Progress"},
            "Priority": {"Name": "High"},
        }
        for i in range(1, 13)
    ]
    stories = [
        {"Id": 3001, "Name": "Story 1", "EntityState": {"Name": "In Progress"}, "Effort": 5},
        {"Id": 3002, "Name": "Story 2", "EntityState": {"Name": "In Progress"}, "Effort": 3},
        {"Id": 3003, "Name": "Story 3", "EntityState": {"Name": "Done"}, "Effort": 2},
        {"Id": 3004, "Name": "Story 4", "EntityState": {"Name": "Done"}, "Effort": 8},
        {"Id": 3005, "Name": "Story 5", "EntityState": {"Name": "Open"}, "Effort": 1},
        {"Id": 3006, "Name": "Story 6", "EntityState": {"Name": "Open"}, "Effort": 4},
    ]
    bugs = [
        {"Id": 4001, "Name": "Bug 1", "EntityState": {"Name": "Open"}},
        {"Id": 4002, "Name": "Bug 2", "EntityState": {"Name": "Open"}},
        {"Id": 4003, "Name": "Bug 3", "EntityState": {"Name": "Done"}},
    ]
    tasks = [
        {"Id": 5001, "Name": "Task 1", "EntityState": {"Name": "In Progress"}, "TimeSpent": 4, "TimeRemain": 2},
        {"Id": 5002, "Name": "Task 2", "EntityState": {"Name": "In Progress"}, "TimeSpent": None, "TimeRemain": None},
    ]
    _write_fake_tpcli(
        tmp_path,
        team=team,
        features=features,
        stories=stories,
        bugs=bugs,
        tasks=tasks,
        log_file=log_file,
    )

    result = _run_describe_team(
        ["4242"],
        bin_dir=tmp_path,
        env_overrides={
            "TP_TOKEN": "test-secret-token",
            "TP_URL": "https://tp.example.com",
        },
    )

    assert result.returncode == 0, result.stderr
    out = result.stdout

    # Header & team details
    assert "TEAM PROFILE: 4242" in out
    assert '"Name": "Platform Engineering"' in out
    assert '"Owner": "Alice"' in out
    assert '"Status": "Active"' in out
    assert '"PeopleCount": 8' in out
    assert '"ART": "Core ART"' in out
    assert '"JIRA_Project": "PLAT"' in out

    # Features: 12 total, head -10 caps listed items at 10
    assert "Total Features: 12" in out
    assert "  2001: Feature 1 [In Progress] - Priority: High" in out
    assert "  2010: Feature 10 [In Progress] - Priority: High" in out
    assert "  2011: Feature 11" not in out

    # User stories: 6 total, 23 effort, 4 open, 2 done, capped at 5 listed
    assert "Total Stories: 6" in out
    assert "Total Effort: 23 points" in out
    assert "Status: 4 open, 2 done" in out
    assert "  In Progress: 2 stories, 8 effort" in out
    assert "  Done: 2 stories, 10 effort" in out
    assert "  Open: 2 stories, 5 effort" in out
    assert "  3005: Story 5 [Open] - 1 effort" in out
    assert "  3006: Story 6" not in out

    # Bugs & Tasks
    assert "Total Bugs: 3" in out
    assert "  Open: 2 bugs" in out
    assert "  Done: 1 bugs" in out
    assert "Total Tasks: 2" in out
    assert "  In Progress: 2 tasks, 4 spent, 2 remaining" in out

    # Workload summary & UI URL
    assert "Total Work Items: 23" in out
    assert "Features:  12" in out
    assert "Stories:   6" in out
    assert "Bugs:      3" in out
    assert "Tasks:     2" in out
    assert "View in UI: https://tp.example.com/RestUI/Board.aspx#boardPopup=team/4242/silent" in out

    # Verify tpcli invocations and passed credentials
    calls = log_file.read_text().splitlines()
    assert calls == [
        "https://tp.example.com|test-secret-token|get Teams 4242",
        "https://tp.example.com|test-secret-token|list Features --where Team.Id eq 4242 --take 100",
        "https://tp.example.com|test-secret-token|list UserStories --where Team.Id eq 4242 --take 100",
        "https://tp.example.com|test-secret-token|list Bugs --where Team.Id eq 4242 --take 100",
        "https://tp.example.com|test-secret-token|list Tasks --where Team.Id eq 4242 --take 100",
    ]


def test_defaults_and_empty_workload(tmp_path: Path) -> None:
    log_file = tmp_path / "tpcli.log"
    team = {
        "Name": "Archived Team",
        "Owner": {"FirstName": "Bob"},
        "IsActive": False,
        "AgileReleaseTrain": {"Name": None},
        "CustomFields": [
            {"Name": "People Count", "Value": 0},
            {"Name": "JIRA Project Key", "Value": "ARC"},
        ],
    }
    _write_fake_tpcli(
        tmp_path,
        team=team,
        features=[],
        stories=[],
        bugs=[],
        tasks=[],
        log_file=log_file,
    )

    result = _run_describe_team(
        [],
        bin_dir=tmp_path,
        env_overrides={"TP_TOKEN": "tok"},
    )

    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert "TEAM PROFILE: 1001" in out
    assert '"Status": "Inactive"' in out
    assert "Total Work Items: 0" in out
    assert "First 5 Stories:" not in out
    assert "Bug Summary:" not in out
    assert "Task Summary:" not in out
    assert "View in UI: https://example.tpondemand.com/RestUI/Board.aspx#boardPopup=team/1001/silent" in out


def test_tpcli_env_var_overrides_binary_name(tmp_path: Path) -> None:
    log_file = tmp_path / "custom.log"
    custom_cli = _write_fake_tpcli(
        tmp_path,
        team={
            "Name": "Custom CLI Team",
            "Owner": {"FirstName": "Eve"},
            "IsActive": True,
            "AgileReleaseTrain": {"Name": "ART-1"},
            "CustomFields": [
                {"Name": "People Count", "Value": 3},
                {"Name": "JIRA Project Key", "Value": "CUS"},
            ],
        },
        features=[],
        stories=[],
        bugs=[],
        tasks=[],
        log_file=log_file,
        name="my-custom-tpcli",
    )

    result = _run_describe_team(
        ["77"],
        bin_dir=tmp_path,
        env_overrides={"TP_TOKEN": "tok", "TPCLI": str(custom_cli)},
    )

    assert result.returncode == 0, result.stderr
    assert '"Name": "Custom CLI Team"' in result.stdout
    assert log_file.exists()
    assert "get Teams 77" in log_file.read_text()
