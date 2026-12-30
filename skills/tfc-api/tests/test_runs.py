"""Offline tests for TFC run lifecycle scripts."""
from __future__ import annotations

import json
from pathlib import Path

from conftest import TfcTestEnv


# ---------------------------------------------------------------------------
# list-runs.sh & list-runs-auto.sh
# ---------------------------------------------------------------------------

def test_list_runs_happy_path_and_missing_args(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("list-runs.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces/app-prod",
            "body": {"data": {"id": "ws-prod1"}},
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/workspaces/ws-prod1/runs",
            "query": {"page[size]": "5"},
            "body": {
                "data": [
                    {
                        "id": "run-aaa111",
                        "attributes": {
                            "status": "applied",
                            "created-at": "2026-01-01T12:00:00Z",
                            "message": "Deploy v1",
                        },
                    },
                    {
                        "id": "run-bbb222",
                        "attributes": {
                            "status": "planned",
                            "created-at": "2026-01-02T12:00:00Z",
                            "message": None,
                        },
                    },
                ]
            },
        },
    ])

    res = tfc_env.run_script("list-runs.sh", "my-org", "app-prod", "5")
    assert res.returncode == 0
    assert "run-aaa111" in res.stdout
    assert "run-bbb222" in res.stdout
    assert "Total: 2 runs" in res.stdout


def test_list_runs_workspace_not_found(tfc_env: TfcTestEnv) -> None:
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces/missing-ws",
            "body": {"errors": [{"status": "404", "title": "not found"}]},
        }
    ])

    res = tfc_env.run_script("list-runs.sh", "my-org", "missing-ws")
    assert res.returncode == 1
    assert "Workspace not found" in res.stdout


def test_list_runs_auto_detects_workspace_and_lists_runs(tfc_env: TfcTestEnv) -> None:
    cfg = tfc_env.work_dir / "auto-proj"
    cfg.mkdir()
    (cfg / "terraform.tf").write_text(
        'terraform {\n'
        '  backend "remote" {\n'
        '    organization = "my-org"\n'
        '    workspaces {\n'
        '      name = "auto-ws"\n'
        '    }\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces/auto-ws",
            "body": {"data": {"id": "ws-auto99"}},
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/workspaces/ws-auto99/runs",
            "query": {"page[size]": "3"},
            "body": {
                "data": [
                    {
                        "id": "run-auto1",
                        "attributes": {
                            "status": "applied",
                            "created-at": "2026-01-03T00:00:00Z",
                            "message": "Auto check",
                        },
                    }
                ]
            },
        },
    ])

    res = tfc_env.run_script("list-runs-auto.sh", str(cfg), "3")
    assert res.returncode == 0
    assert "Detected workspace: my-org/auto-ws" in res.stdout
    assert "run-auto1" in res.stdout


# ---------------------------------------------------------------------------
# trigger-run.sh
# ---------------------------------------------------------------------------

def test_trigger_run_destroy_and_payload(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("trigger-run.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces/app-dev",
            "body": {"data": {"id": "ws-dev1"}},
        },
        {
            "method": "POST",
            "url": "https://app.terraform.io/api/v2/runs",
            "body": {"data": {"id": "run-new777"}},
        },
    ])

    res = tfc_env.run_script("trigger-run.sh", "my-org", "app-dev", "true", "Decommission dev")
    assert res.returncode == 0
    assert "run-new777" in res.stdout
    post_req = tfc_env.requests()[1]
    assert post_req["method"] == "POST"
    assert post_req["stdin_json"]["data"]["attributes"]["is-destroy"] is True
    assert post_req["stdin_json"]["data"]["attributes"]["message"] == "Decommission dev"
    assert post_req["stdin_json"]["data"]["relationships"]["workspace"]["data"]["id"] == "ws-dev1"


def test_trigger_run_workspace_not_found(tfc_env: TfcTestEnv) -> None:
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces/no-such-ws",
            "body": {"errors": [{"title": "not found"}]},
        }
    ])

    res = tfc_env.run_script("trigger-run.sh", "my-org", "no-such-ws")
    assert res.returncode == 1
    assert "Could not find workspace ID" in res.stderr


# ---------------------------------------------------------------------------
# apply-run.sh
# ---------------------------------------------------------------------------

def test_apply_run_success_and_error(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("apply-run.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "POST",
            "url": "https://app.terraform.io/api/v2/runs/run-ok1/actions/apply",
            "body": "",
        },
        {
            "method": "POST",
            "url": "https://app.terraform.io/api/v2/runs/run-err1/actions/apply",
            "body": {"errors": [{"detail": "run is not confirmable"}]},
        },
    ])

    res_ok = tfc_env.run_script("apply-run.sh", "run-ok1", "Ship it")
    assert res_ok.returncode == 0
    assert "Apply triggered successfully" in res_ok.stdout
    assert tfc_env.requests()[0]["items"]["comment"] == "Ship it"

    res_err = tfc_env.run_script("apply-run.sh", "run-err1")
    assert res_err.returncode == 1
    assert "run is not confirmable" in res_err.stdout


# ---------------------------------------------------------------------------
# cancel-run.sh
# ---------------------------------------------------------------------------

def test_cancel_run_success_and_error(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("cancel-run.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "POST",
            "url": "https://app.terraform.io/api/v2/runs/run-can1/actions/cancel",
            "body": "",
        },
        {
            "method": "POST",
            "url": "https://app.terraform.io/api/v2/runs/run-can-err/actions/cancel",
            "body": {"errors": [{"detail": "transition not allowed"}]},
        },
    ])

    res_ok = tfc_env.run_script("cancel-run.sh", "run-can1", "Superseded")
    assert res_ok.returncode == 0
    assert "cancellation requested" in res_ok.stdout
    assert "Comment: Superseded" in res_ok.stdout

    res_err = tfc_env.run_script("cancel-run.sh", "run-can-err")
    assert res_err.returncode == 1
    assert "Cancel failed" in res_err.stdout


# ---------------------------------------------------------------------------
# wait-for-run.sh
# ---------------------------------------------------------------------------

def test_wait_for_run_polls_until_terminal_state(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("wait-for-run.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/runs/run-poll1",
            "sequence": [
                {"body": {"data": {"attributes": {"status": "planning"}}}},
                {"body": {"data": {"attributes": {"status": "planned"}}}},
                {"body": {"data": {"attributes": {"status": "applied"}}}},
            ],
        }
    ])

    res = tfc_env.run_script("wait-for-run.sh", "run-poll1", "60", "5")
    assert res.returncode == 0
    assert "reached terminal state: applied" in res.stdout
    assert res.stdout.strip().splitlines()[-1] == "applied"
    assert len(tfc_env.requests()) == 3
    assert tfc_env.sleeps() == ["5", "5"]


def test_wait_for_run_timeout_exits_1(tfc_env: TfcTestEnv) -> None:
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/runs/run-slow1",
            "body": {"data": {"attributes": {"status": "planning"}}},
        }
    ])

    res = tfc_env.run_script("wait-for-run.sh", "run-slow1", "0", "1")
    assert res.returncode == 1
    assert "Timeout reached" in res.stdout


# ---------------------------------------------------------------------------
# get-plan.sh
# ---------------------------------------------------------------------------

def test_get_plan_parses_jsonl_log(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("get-plan.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    plan_id = "plan-test-offline-1"
    log_url = "https://archivist.example.com/v1/object/plan-log-1"
    jsonl_lines = "\n".join([
        json.dumps({"type": "planned_change", "@message": "aws_s3_bucket.logs: Plan to create"}, separators=(",", ":")),
        json.dumps({"type": "change_summary", "@message": "Plan: 1 to add, 0 to change, 0 to destroy."}, separators=(",", ":")),
        json.dumps({"severity": "warning", "diagnostic": {"summary": "Deprecated attribute"}}, separators=(",", ":")),
        json.dumps({"severity": "error", "diagnostic": {"summary": "Quota limit", "detail": "Too many buckets"}}, separators=(",", ":")),
    ]) + "\n"

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/runs/run-plan1",
            "query": {"include": "plan"},
            "body": {
                "data": {
                    "attributes": {
                        "status": "planned",
                        "message": "Check infra",
                        "created-at": "2026-01-01T00:00:00Z",
                        "has-changes": True,
                        "resource-additions": 1,
                        "resource-changes": 0,
                        "resource-destructions": 0,
                    },
                    "relationships": {"plan": {"data": {"id": plan_id}}},
                }
            },
        },
        {
            "method": "GET",
            "url": f"https://app.terraform.io/api/v2/plans/{plan_id}",
            "body": {"data": {"attributes": {"log-read-url": log_url}}},
        },
        {
            "method": "GET",
            "url": log_url,
            "body": jsonl_lines,
        },
    ])

    tmp_log = Path(f"/tmp/tfc-plan-{plan_id}.jsonl")
    try:
        res = tfc_env.run_script("get-plan.sh", "run-plan1")
        assert res.returncode == 0
        assert "aws_s3_bucket.logs: Plan to create" in res.stdout
        assert "Plan: 1 to add, 0 to change, 0 to destroy." in res.stdout
        assert "Deprecated attribute" in res.stdout
        assert "Quota limit: Too many buckets" in res.stdout
    finally:
        tmp_log.unlink(missing_ok=True)


def test_get_plan_missing_plan_id_exits_1(tfc_env: TfcTestEnv) -> None:
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/runs/run-noplan",
            "body": {
                "data": {
                    "attributes": {"status": "pending", "message": None, "created-at": "2026-01-01T00:00:00Z"},
                    "relationships": {"plan": {"data": None}},
                }
            },
        }
    ])

    res = tfc_env.run_script("get-plan.sh", "run-noplan")
    assert res.returncode == 1
    assert "No plan found" in res.stdout


# ---------------------------------------------------------------------------
# get-apply.sh
# ---------------------------------------------------------------------------

def test_get_apply_parses_jsonl_log(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("get-apply.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    apply_id = "apply-test-offline-1"
    log_url = "https://archivist.example.com/v1/object/apply-log-1"
    jsonl_lines = "\n".join([
        json.dumps({"type": "apply_complete", "hook": {"action": "create", "resource": {"addr": "aws_s3_bucket.new"}}}, separators=(",", ":")),
        json.dumps({"type": "apply_complete", "hook": {"action": "update", "resource": {"addr": "aws_iam_role.app"}}}, separators=(",", ":")),
        json.dumps({"type": "apply_complete", "hook": {"action": "delete", "resource": {"addr": "aws_sqs_queue.old"}}}, separators=(",", ":")),
        json.dumps({"severity": "error", "diagnostic": {"summary": "Apply error", "detail": "Access denied"}}, separators=(",", ":")),
    ]) + "\n"

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/runs/run-app1",
            "query": {"include": "apply"},
            "body": {
                "data": {
                    "attributes": {
                        "status": "applied",
                        "message": "Apply changes",
                        "created-at": "2026-01-01T00:00:00Z",
                        "has-changes": True,
                    },
                    "relationships": {"apply": {"data": {"id": apply_id}}},
                }
            },
        },
        {
            "method": "GET",
            "url": f"https://app.terraform.io/api/v2/applies/{apply_id}",
            "body": {"data": {"attributes": {"status": "finished", "log-read-url": log_url}}},
        },
        {
            "method": "GET",
            "url": log_url,
            "body": jsonl_lines,
        },
    ])

    tmp_log = Path(f"/tmp/tfc-apply-{apply_id}.jsonl")
    try:
        res = tfc_env.run_script("get-apply.sh", "run-app1")
        assert res.returncode == 0
        assert "+ aws_s3_bucket.new" in res.stdout
        assert "~ aws_iam_role.app" in res.stdout
        assert "- aws_sqs_queue.old" in res.stdout
        assert "Apply error: Access denied" in res.stdout
    finally:
        tmp_log.unlink(missing_ok=True)


def test_get_apply_plan_only_run_exits_0(tfc_env: TfcTestEnv) -> None:
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/runs/run-planonly",
            "body": {
                "data": {
                    "attributes": {"status": "planned_and_finished", "has-changes": False},
                    "relationships": {"apply": {"data": None}},
                }
            },
        }
    ])

    res = tfc_env.run_script("get-apply.sh", "run-planonly")
    assert res.returncode == 0
    assert "No apply found for this run" in res.stdout
