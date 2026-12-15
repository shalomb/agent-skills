#!/usr/bin/env python3
"""
Follows a Harness Pipeline execution: status, per-step results, resolved step
parameters, and a connected-delegate check.
Follows 12-factor configuration (CLI args -> ENV -> ~/.config/harness/<profile>).

Usage:
    python3 get_execution.py (--execution <planExecutionId> | --pipeline <pipeline-id>) \
        [--org <org-id>] [--project <project-id>] [--wait [--timeout 600] [--interval 5]]

Exit codes: 0 Success, 1 any other final status or error, 2 wait timeout.
"""

import sys
import time
import argparse
from pathlib import Path
import requests

# harness-core is a sibling skill; put its scripts/ on the path (see harness-core/SKILL.md)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness-core" / "scripts"))
from harness_config import load_harness_config  # noqa: E402

IN_PROGRESS = {
    "Running", "Queued", "AsyncWaiting", "NotStarted", "Waiting",
    "InterventionWaiting", "ResourceWaiting", "ApprovalWaiting",
}


def _resolve(cfg, org_id, project_id):
    org = org_id or cfg.org_id
    project = project_id or cfg.project_id
    if not org or not project:
        raise ValueError("Both org_id and project_id are required.")
    return org, project, f"accountIdentifier={cfg.account_id}&orgIdentifier={org}&projectIdentifier={project}"


def latest_execution_id(pipeline_id, org_id=None, project_id=None, cfg=None) -> str:
    """planExecutionId of the most recent execution of a pipeline."""
    if cfg is None:
        cfg = load_harness_config(org_id=org_id, project_id=project_id)
    _, _, query = _resolve(cfg, org_id, project_id)
    url = (f"{cfg.base_url}/pipeline/api/pipelines/execution/summary?{query}"
           f"&pipelineIdentifier={pipeline_id}&size=1")
    resp = requests.post(url, json={"filterType": "PipelineExecution"}, headers=cfg.headers(), timeout=30)
    if not resp.ok:
        raise RuntimeError(f"Failed to list executions ({resp.status_code}): {resp.text}")
    content = ((resp.json() or {}).get("data") or {}).get("content") or []
    if not content:
        raise RuntimeError(f"No executions found for pipeline '{pipeline_id}'.")
    return content[0]["planExecutionId"]


def fetch_execution(plan_execution_id, org_id=None, project_id=None, cfg=None) -> dict:
    if cfg is None:
        cfg = load_harness_config(org_id=org_id, project_id=project_id)
    _, _, query = _resolve(cfg, org_id, project_id)
    url = (f"{cfg.base_url}/pipeline/api/pipelines/execution/v2/{plan_execution_id}"
           f"?{query}&renderFullBottomGraph=true")
    resp = requests.get(url, headers=cfg.headers(), timeout=30)
    if not resp.ok:
        raise RuntimeError(
            f"Failed to fetch execution '{plan_execution_id}' ({resp.status_code}): {resp.text}"
        )
    return resp.json()


def execution_status(execution: dict) -> str:
    summary = (execution.get("data") or {}).get("pipelineExecutionSummary") or {}
    return summary.get("status") or ""


def wait_for_execution(plan_execution_id, org_id=None, project_id=None, cfg=None,
                       timeout=600.0, interval=5.0, sleep=time.sleep, clock=time.monotonic):
    """Poll until the status leaves IN_PROGRESS. Raises TimeoutError on timeout."""
    deadline = clock() + timeout
    while True:
        execution = fetch_execution(plan_execution_id, org_id, project_id, cfg)
        if execution_status(execution) not in IN_PROGRESS:
            return execution
        if clock() + interval > deadline:
            raise TimeoutError(
                f"Execution '{plan_execution_id}' still {execution_status(execution) or 'unknown'} "
                f"after {timeout}s"
            )
        sleep(interval)


def step_results(execution: dict) -> list[dict]:
    """[{identifier, status, message}] for every node in the execution graph."""
    nodes = (((execution.get("data") or {}).get("executionGraph") or {}).get("nodeMap")) or {}
    return [
        {
            "identifier": n.get("identifier"),
            "status": n.get("status"),
            "message": (n.get("failureInfo") or {}).get("message"),
        }
        for n in nodes.values()
    ]


def step_parameters(execution: dict, step_identifier: str) -> dict:
    """Resolved stepParameters of the step with the given identifier ({} if absent)."""
    nodes = (((execution.get("data") or {}).get("executionGraph") or {}).get("nodeMap")) or {}
    for node in nodes.values():
        if node.get("identifier") == step_identifier:
            return node.get("stepParameters") or {}
    return {}


def plan_execution_id(trigger_response: dict) -> str:
    """Execution id from an execute_pipeline response (data.planExecution.uuid).

    Prefer this over latest_execution_id right after a trigger: the execution
    summary list lags a few seconds behind a new run.
    """
    uuid = (((trigger_response or {}).get("data") or {}).get("planExecution") or {}).get("uuid")
    if not uuid:
        raise RuntimeError("trigger response has no data.planExecution.uuid")
    return uuid


def connected_delegates(org_id=None, project_id=None, cfg=None) -> list[dict]:
    """Delegates currently connected. Raises RuntimeError on a non-2xx response.

    Tries GET listDelegates, then POST with a {"filterType": "Delegate"} body (the API
    rejects an empty one) when GET is not allowed (405). Tolerates several response shapes: a list under data /
    resource / resource.delegates, or a bare list. A delegate counts as connected
    when its `connected` flag is true, or when the flag is absent and it is not
    reported disconnected.
    """
    if cfg is None:
        cfg = load_harness_config(org_id=org_id, project_id=project_id)
    _, _, query = _resolve(cfg, org_id, project_id)
    url = f"{cfg.base_url}/ng/api/delegate-setup/listDelegates?{query}"
    resp = requests.get(url, headers=cfg.headers(), timeout=30)
    if resp.status_code in (404, 405):
        resp = requests.post(url, json={"filterType": "Delegate"}, headers=cfg.headers(), timeout=30)
    if not resp.ok:
        raise RuntimeError(f"Failed to list delegates ({resp.status_code}): {resp.text}")

    body = resp.json()
    items = body
    if isinstance(body, dict):
        for key in ("data", "resource"):
            items = body.get(key)
            if isinstance(items, dict):
                items = items.get("delegates") or items.get("content")
            if items is not None:
                break
    if not isinstance(items, list):
        return []
    return [d for d in items if isinstance(d, dict) and d.get("connected", True)
            and d.get("status", "CONNECTED") not in ("DISCONNECTED",)]


def main():
    parser = argparse.ArgumentParser(description="Show or wait for a Harness Pipeline execution")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--execution", help="planExecutionId")
    group.add_argument("--pipeline", help="Pipeline Identifier (uses its latest execution)")
    parser.add_argument("--org", help="Harness Org Identifier (defaults to config)")
    parser.add_argument("--project", help="Harness Project Identifier (defaults to config)")
    parser.add_argument("--wait", action="store_true", help="Poll until the execution finishes")
    parser.add_argument("--timeout", type=float, default=600, help="Wait timeout in seconds")
    parser.add_argument("--interval", type=float, default=5, help="Poll interval in seconds")
    args = parser.parse_args()

    try:
        cfg = load_harness_config(org_id=args.org, project_id=args.project)
        plan_id = args.execution or latest_execution_id(
            args.pipeline, args.org, args.project, cfg)
        if args.wait:
            execution = wait_for_execution(plan_id, args.org, args.project, cfg,
                                           timeout=args.timeout, interval=args.interval)
        else:
            execution = fetch_execution(plan_id, args.org, args.project, cfg)
    except TimeoutError as e:
        print(f"❌ Timeout: {e}", file=sys.stderr)
        sys.exit(2)
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)

    summary = (execution.get("data") or {}).get("pipelineExecutionSummary") or {}
    status = execution_status(execution)
    print(f"planExecutionId: {plan_id}")
    print(f"status: {status}")
    print(f"runSequence: {summary.get('runSequence')}")
    for r in step_results(execution):
        line = f"  {r['identifier']}: {r['status']}"
        if r["message"]:
            line += f" - {r['message']}"
        print(line)
    sys.exit(0 if status == "Success" else 1)


if __name__ == "__main__":
    main()
