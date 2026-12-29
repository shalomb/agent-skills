#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Fetch GitHub PR metadata, linked issues, Jira keys, and failed CI jobs.

Usage:
    pr_context.py <pr-url-or-owner/repo#N>

Exit codes:
    0  Success (JSON printed to stdout)
    1  GitHub CLI or API failure
    2  Invalid arguments or PR reference
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from urllib.parse import urlparse

# GitHub CLI API calls normally finish in <5s; 30s bounds slow networks without hanging.
GH_TIMEOUT_SECONDS = 30
# Cap workflow runs queried to the most recent 10 on the PR branch.
MAX_WORKFLOW_RUNS = 10
# Match uppercase Jira-style project keys (e.g. PROJ-123) without matching hex/dates.
JIRA_KEY_RE = re.compile(r"\b([A-Z][A-Z0-9]{1,9}-\d+)\b")
SHORTHAND_RE = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#(\d+)$")
URL_PATH_RE = re.compile(r"^/([^/]+)/([^/]+)/pull/(\d+)(?:/.*)?$")

PR_GRAPHQL_QUERY = """
query($owner: String!, $repo: String!, $number: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $number) {
      number
      title
      url
      state
      body
      baseRefName
      headRefName
      headRefOid
      isCrossRepository
      author { login }
      closingIssuesReferences(first: 10) {
        totalCount
        pageInfo { hasNextPage }
        nodes { number title url state }
      }
      files(first: 100) {
        totalCount
        pageInfo { hasNextPage }
        nodes { path additions deletions }
      }
      reviewThreads(first: 50) {
        totalCount
        pageInfo { hasNextPage }
        nodes {
          isResolved
          path
          line
          comments(first: 1) {
            nodes { body author { login } }
          }
        }
      }
      commits(last: 1) {
        nodes {
          commit {
            statusCheckRollup {
              state
              contexts(first: 50) {
                pageInfo { hasNextPage }
                nodes {
                  __typename
                  ... on CheckRun { name status conclusion }
                  ... on StatusContext { context state }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""


@dataclass(frozen=True)
class PrRef:
    owner: str
    repo: str
    number: int
    host: str | None = None


def parse_pr_ref(raw: str) -> PrRef:
    """Parse a GitHub PR URL or owner/repo#N shorthand."""
    value = raw.strip()
    if not value:
        raise ValueError("PR reference is empty; pass a PR URL or owner/repo#N.")

    short = SHORTHAND_RE.match(value)
    if short:
        return PrRef(short.group(1), short.group(2), int(short.group(3)))

    parsed = urlparse(value)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        match = URL_PATH_RE.match(parsed.path.rstrip("/"))
        if match:
            host = parsed.hostname
            return PrRef(
                owner=match.group(1),
                repo=match.group(2),
                number=int(match.group(3)),
                host=None if host == "github.com" else host,
            )

    raise ValueError(
        f"Invalid PR reference '{raw}'; expected https://<host>/<owner>/<repo>/pull/<N> "
        "or <owner>/<repo>#<N>."
    )


def run_gh(args: list[str], host: str | None = None) -> tuple[str, str, int]:
    """Run gh CLI with optional --hostname for GitHub Enterprise."""
    cmd = ["gh", *args]
    if host and args and args[0] == "api":
        cmd = ["gh", "api", "--hostname", host, *args[1:]]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT_SECONDS,
        )
        return proc.stdout.strip(), proc.stderr.strip(), proc.returncode
    except FileNotFoundError:
        return "", "gh CLI not found on PATH; install https://cli.github.com/", 127
    except subprocess.TimeoutExpired:
        return "", f"gh command timed out after {GH_TIMEOUT_SECONDS}s", 1


def fetch_pr_context(ref: PrRef) -> dict:
    """Fetch PR metadata, closing issues, Jira keys, and failed CI runs."""
    stdout, stderr, rc = run_gh(
        [
            "api",
            "graphql",
            "-f",
            f"query={PR_GRAPHQL_QUERY}",
            "-f",
            f"owner={ref.owner}",
            "-f",
            f"repo={ref.repo}",
            "-F",
            f"number={ref.number}",
        ],
        host=ref.host,
    )
    if rc != 0:
        raise RuntimeError(f"gh api graphql failed: {stderr or stdout}")

    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON from gh api graphql: {exc}") from exc

    if payload.get("errors"):
        messages = "; ".join(e.get("message", str(e)) for e in payload["errors"])
        raise RuntimeError(f"GitHub GraphQL error: {messages}")

    pr = (payload.get("data") or {}).get("repository", {}).get("pullRequest")
    if not pr:
        raise RuntimeError(f"PR {ref.owner}/{ref.repo}#{ref.number} not found.")

    body = pr.get("body") or ""
    title = pr.get("title") or ""
    closing_conn = pr.get("closingIssuesReferences") or {}
    closing = closing_conn.get("nodes") or []
    jira_keys = sorted(set(JIRA_KEY_RE.findall(f"{title}\n{body}")))
    files_conn = pr.get("files") or {}
    changed_files = files_conn.get("nodes") or []
    threads_conn = pr.get("reviewThreads") or {}

    unresolved_threads = []
    for thread in threads_conn.get("nodes") or []:
        if thread.get("isResolved"):
            continue
        first_comment = ((thread.get("comments") or {}).get("nodes") or [{}])[0]
        unresolved_threads.append(
            {
                "path": thread.get("path"),
                "line": thread.get("line"),
                "author": (first_comment.get("author") or {}).get("login"),
                "body": (first_comment.get("body") or "")[:300],
            }
        )

    rollup_state, failed_status_checks, checks_truncated = extract_status_checks(pr)
    head_sha = pr.get("headRefOid")
    is_cross_repo = bool(pr.get("isCrossRepository"))
    ci_runs, ci_error, ci_note = fetch_ci_runs(
        ref,
        pr.get("headRefName") or "",
        head_sha=head_sha,
        is_cross_repo=is_cross_repo,
    )

    truncated = {
        "files": bool((files_conn.get("pageInfo") or {}).get("hasNextPage")),
        "review_threads": bool((threads_conn.get("pageInfo") or {}).get("hasNextPage")),
        "closing_issues": bool((closing_conn.get("pageInfo") or {}).get("hasNextPage")),
        "status_checks": checks_truncated,
    }

    return {
        "owner": ref.owner,
        "repo": ref.repo,
        "number": pr.get("number", ref.number),
        "title": title,
        "url": pr.get("url"),
        "state": pr.get("state"),
        "author": (pr.get("author") or {}).get("login"),
        "base_ref": pr.get("baseRefName"),
        "head_ref": pr.get("headRefName"),
        "head_sha": head_sha,
        "is_cross_repository": is_cross_repo,
        "linked_issues": closing,
        "jira_keys": jira_keys,
        "changed_files": changed_files,
        "total_changed_files": files_conn.get("totalCount", len(changed_files)),
        "unresolved_threads": unresolved_threads,
        "total_review_threads": threads_conn.get("totalCount", len(threads_conn.get("nodes") or [])),
        "truncated": truncated,
        "status_rollup_state": rollup_state,
        "failed_status_checks": failed_status_checks,
        "ci_runs": ci_runs,
        "ci_error": ci_error,
        "ci_note": ci_note,
        "failed_ci_runs": sum(1 for r in ci_runs if r.get("conclusion") == "failure"),
    }


def extract_status_checks(pr: dict) -> tuple[str | None, list[dict], bool]:
    """Extract combined status rollup state, failing checks, and truncation flag."""
    commit_nodes = (pr.get("commits") or {}).get("nodes") or []
    if not commit_nodes:
        return None, [], False
    rollup = ((commit_nodes[0] or {}).get("commit") or {}).get("statusCheckRollup") or {}
    rollup_state = rollup.get("state")
    contexts_conn = rollup.get("contexts") or {}
    checks_truncated = bool((contexts_conn.get("pageInfo") or {}).get("hasNextPage"))
    failed: list[dict] = []
    for ctx in contexts_conn.get("nodes") or []:
        typename = ctx.get("__typename")
        if typename == "CheckRun":
            conclusion = (ctx.get("conclusion") or "").upper()
            if conclusion in ("FAILURE", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"):
                failed.append({"name": ctx.get("name"), "kind": "CheckRun", "state": conclusion})
        elif typename == "StatusContext":
            state = (ctx.get("state") or "").upper()
            if state in ("FAILURE", "ERROR"):
                failed.append({"name": ctx.get("context"), "kind": "StatusContext", "state": state})
    return rollup_state, failed, checks_truncated


def fetch_ci_runs(
    ref: PrRef,
    branch: str,
    head_sha: str | None = None,
    is_cross_repo: bool = False,
) -> tuple[list[dict], str | None, str | None]:
    """Fetch recent GitHub Actions runs for the PR head commit and failed jobs."""
    if not branch:
        return [], None, None
    if is_cross_repo:
        return (
            [],
            None,
            "skipped gh run list for cross-repository fork PR; inspect failed_status_checks",
        )

    repo_arg = f"{ref.host}/{ref.owner}/{ref.repo}" if ref.host else f"{ref.owner}/{ref.repo}"
    stdout, stderr, rc = run_gh(
        [
            "run",
            "list",
            "--repo",
            repo_arg,
            "--branch",
            branch,
            "--limit",
            str(MAX_WORKFLOW_RUNS),
            "--json",
            "databaseId,headSha,name,workflowName,status,conclusion,createdAt",
        ]
    )
    if rc != 0:
        return [], f"gh run list failed: {stderr or stdout}", None

    try:
        raw_runs = json.loads(stdout) if stdout else []
    except json.JSONDecodeError as exc:
        return [], f"Invalid JSON from gh run list: {exc}", None

    runs: list[dict] = []
    for run in raw_runs:
        run_sha = run.get("headSha")
        if head_sha and run_sha and run_sha != head_sha:
            continue
        run_id = run.get("databaseId")
        entry = {
            "database_id": run_id,
            "head_sha": run_sha,
            "name": run.get("name"),
            "workflow_name": run.get("workflowName"),
            "status": run.get("status"),
            "conclusion": run.get("conclusion"),
            "created_at": run.get("createdAt"),
            "failed_jobs": [],
        }
        if run.get("conclusion") == "failure" and run_id is not None:
            j_out, _, j_rc = run_gh(
                [
                    "run",
                    "view",
                    str(run_id),
                    "--repo",
                    repo_arg,
                    "--json",
                    "jobs",
                ]
            )
            if j_rc == 0 and j_out:
                try:
                    jobs_data = json.loads(j_out).get("jobs") or []
                    entry["failed_jobs"] = [
                        {
                            "name": job.get("name"),
                            "failed_steps": [
                                step.get("name")
                                for step in (job.get("steps") or [])
                                if step.get("conclusion") == "failure"
                            ],
                        }
                        for job in jobs_data
                        if job.get("conclusion") == "failure"
                    ]
                except json.JSONDecodeError:
                    entry["failed_jobs_error"] = "Could not parse gh run view JSON"
        runs.append(entry)
    return runs, None, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch GitHub PR metadata, linked issues, Jira keys, and CI failures as JSON."
    )
    parser.add_argument(
        "pr_ref",
        help="GitHub PR URL (https://github.com/owner/repo/pull/123) or shorthand (owner/repo#123)",
    )
    args = parser.parse_args(argv)

    try:
        ref = parse_pr_ref(args.pr_ref)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    try:
        result = fetch_pr_context(ref)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
