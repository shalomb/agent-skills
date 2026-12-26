"""Offline acceptance tests for pr_context.py and post_pr_review.py."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
PR_CONTEXT = SCRIPTS_DIR / "pr_context.py"
POST_PR_REVIEW = SCRIPTS_DIR / "post_pr_review.py"

scenarios("features/pr_helpers.feature")


@pytest.fixture
def ctx(tmp_path: Path) -> dict:
    return {"tmp": tmp_path, "env": os.environ.copy()}


def install_fake_gh(ctx: dict, script_body: str) -> None:
    bin_dir = ctx["tmp"] / "bin"
    bin_dir.mkdir(exist_ok=True)
    gh_path = bin_dir / "gh"
    gh_path.write_text(f"#!/usr/bin/env python3\n{script_body}\n", encoding="utf-8")
    gh_path.chmod(gh_path.stat().st_mode | stat.S_IEXEC)
    ctx["env"]["PATH"] = f"{bin_dir}:{ctx['env'].get('PATH', '')}"


@given("a fake gh CLI returning PR metadata and a failed workflow run")
def fake_gh_pr_context(ctx: dict) -> None:
    install_fake_gh(
        ctx,
        """
import json, sys

args = sys.argv[1:]
if args[:2] == ["api", "graphql"]:
    print(json.dumps({
        "data": {
            "repository": {
                "pullRequest": {
                    "number": 42,
                    "title": "Fix timeout handling (PLAT-901)",
                    "url": "https://github.com/acme/widget/pull/42",
                    "state": "OPEN",
                    "body": "Closes #17 and tracks PLAT-901",
                    "baseRefName": "main",
                    "headRefName": "fix/timeout",
                    "headRefOid": "abc123",
                    "author": {"login": "alice"},
                    "closingIssuesReferences": {
                        "nodes": [{"number": 17, "title": "Timeout bug", "url": "https://github.com/acme/widget/issues/17", "state": "OPEN"}]
                    },
                    "files": {
                        "nodes": [{"path": "src/timeout.py", "additions": 12, "deletions": 3}]
                    },
                    "reviewThreads": {
                        "nodes": [
                            {
                                "isResolved": False,
                                "path": "src/timeout.py",
                                "line": 14,
                                "comments": {"nodes": [{"body": "CRITICAL: unchecked zero timeout", "author": {"login": "bob"}}]},
                            },
                            {
                                "isResolved": True,
                                "path": "src/timeout.py",
                                "line": 5,
                                "comments": {"nodes": [{"body": "fixed", "author": {"login": "bob"}}]},
                            },
                        ]
                    },
                    "commits": {
                        "nodes": [
                            {
                                "commit": {
                                    "statusCheckRollup": {
                                        "state": "FAILURE",
                                        "contexts": {
                                            "nodes": [
                                                {"__typename": "StatusContext", "context": "tfc/plan", "state": "FAILURE"},
                                                {"__typename": "CheckRun", "name": "lint", "status": "COMPLETED", "conclusion": "SUCCESS"},
                                            ]
                                        },
                                    }
                                }
                            }
                        ]
                    },
                }
            }
        }
    }))
elif args[:2] == ["run", "list"]:
    print(json.dumps([
        {
            "databaseId": 987654321,
            "name": "CI",
            "workflowName": "CI",
            "status": "completed",
            "conclusion": "failure",
            "createdAt": "2026-12-20T10:00:00Z",
        }
    ]))
elif args[:3] == ["run", "view", "987654321"]:
    print(json.dumps({
        "jobs": [
            {
                "name": "unit-tests",
                "conclusion": "failure",
                "steps": [
                    {"name": "Run pytest", "conclusion": "failure"},
                    {"name": "Checkout", "conclusion": "success"},
                ],
            }
        ]
    }))
else:
    print(f"unexpected gh invocation: {args}", file=sys.stderr)
    sys.exit(9)
""",
    )


@given(parsers.parse('a fake gh CLI that fails with status {code:d} and stderr "{msg}"'))
def fake_gh_error(ctx: dict, code: int, msg: str) -> None:
    install_fake_gh(
        ctx,
        f"""
import sys
print({msg!r}, file=sys.stderr)
sys.exit({code})
""",
    )


@given(parsers.parse("a fake gh CLI that accepts a review POST and returns review id {review_id:d}"))
def fake_gh_post_review(ctx: dict, review_id: int) -> None:
    install_fake_gh(
        ctx,
        f"""
import json, sys
body = json.loads(sys.stdin.read())
assert body["event"] in ("COMMENT", "APPROVE", "REQUEST_CHANGES")
print(json.dumps({{
    "id": {review_id},
    "html_url": "https://github.com/acme/widget/pull/42#pullrequestreview-{review_id}",
    "state": "COMMENTED",
}}))
""",
    )


@given("a verdict file and valid inline comments JSON")
def verdict_and_valid_comments(ctx: dict) -> None:
    verdict = ctx["tmp"] / "verdict.md"
    verdict.write_text("VERDICT: CHANGES_REQUESTED\n\n## Summary\nFix boundary check.\n", encoding="utf-8")
    comments = ctx["tmp"] / "comments.json"
    comments.write_text(
        json.dumps([{"path": "src/app.py", "line": 42, "body": "CRITICAL: unchecked None"}]),
        encoding="utf-8",
    )
    ctx["verdict"] = verdict
    ctx["comments"] = comments


@given("a verdict file and invalid inline comments JSON")
def verdict_and_invalid_comments(ctx: dict) -> None:
    verdict = ctx["tmp"] / "verdict.md"
    verdict.write_text("VERDICT: COMMENT\n", encoding="utf-8")
    comments = ctx["tmp"] / "bad_comments.json"
    comments.write_text(json.dumps([{"path": "src/app.py", "line": -1, "body": "bad"}]), encoding="utf-8")
    ctx["verdict"] = verdict
    ctx["comments"] = comments


@when(parsers.parse('I run pr_context.py with "{pr_ref}"'))
def run_pr_context(ctx: dict, pr_ref: str) -> None:
    ctx["result"] = subprocess.run(
        [sys.executable, str(PR_CONTEXT), pr_ref],
        capture_output=True,
        text=True,
        env=ctx["env"],
    )


@when(parsers.parse('I run post_pr_review.py in dry-run mode for "{pr_ref}" with event "{event}"'))
def run_post_review_dry(ctx: dict, pr_ref: str, event: str) -> None:
    ctx["result"] = subprocess.run(
        [
            sys.executable,
            str(POST_PR_REVIEW),
            pr_ref,
            "--event",
            event,
            "--body-file",
            str(ctx["verdict"]),
            "--comments-file",
            str(ctx["comments"]),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        env=ctx["env"],
    )


@when(parsers.parse('I run post_pr_review.py for "{pr_ref}" with event "{event}"'))
def run_post_review(ctx: dict, pr_ref: str, event: str) -> None:
    ctx["result"] = subprocess.run(
        [
            sys.executable,
            str(POST_PR_REVIEW),
            pr_ref,
            "--event",
            event,
            "--body-file",
            str(ctx["verdict"]),
            "--comments-file",
            str(ctx["comments"]),
        ],
        capture_output=True,
        text=True,
        env=ctx["env"],
    )


@then(parsers.parse("the command exits with code {expected:d}"))
def check_exit_code(ctx: dict, expected: int) -> None:
    res = ctx["result"]
    assert res.returncode == expected, f"stdout={res.stdout!r}\nstderr={res.stderr!r}"


@then(parsers.parse('the JSON output has "{key}" equal to "{expected}"'))
def check_json_str(ctx: dict, key: str, expected: str) -> None:
    data = json.loads(ctx["result"].stdout)
    assert data[key] == expected


@then(parsers.parse('the JSON output has "{key}" equal to {expected:d}'))
def check_json_int(ctx: dict, key: str, expected: int) -> None:
    data = json.loads(ctx["result"].stdout)
    assert data[key] == expected


@then(parsers.parse('the JSON output has "{key}" equal to true'))
def check_json_true(ctx: dict, key: str) -> None:
    data = json.loads(ctx["result"].stdout)
    assert data[key] is True


@then(parsers.parse('the JSON output lists linked issue {issue_num:d} and Jira key "{jira_key}"'))
def check_issues_and_jira(ctx: dict, issue_num: int, jira_key: str) -> None:
    data = json.loads(ctx["result"].stdout)
    assert any(i["number"] == issue_num for i in data["linked_issues"])
    assert jira_key in data["jira_keys"]


@then(
    parsers.parse(
        'the JSON output includes changed file "{file_path}", failed status check "{check_name}", and {threads:d} unresolved thread'
    )
)
def check_files_checks_threads(ctx: dict, file_path: str, check_name: str, threads: int) -> None:
    data = json.loads(ctx["result"].stdout)
    assert any(f["path"] == file_path for f in data["changed_files"])
    assert any(c["name"] == check_name for c in data["failed_status_checks"])
    assert len(data["unresolved_threads"]) == threads


@then(parsers.parse('the JSON output reports {count:d} failed CI run with failed job "{job}" queried by databaseId'))
def check_failed_ci(ctx: dict, count: int, job: str) -> None:
    data = json.loads(ctx["result"].stdout)
    assert data["failed_ci_runs"] == count
    assert data["ci_runs"][0]["database_id"] == 987654321
    assert data["ci_runs"][0]["failed_jobs"][0]["name"] == job


@then(parsers.parse('stderr mentions "{text}"'))
def check_stderr_contains(ctx: dict, text: str) -> None:
    assert text in ctx["result"].stderr
