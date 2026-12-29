#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Post a GitHub PR review with optional inline diff comments via native gh api.

Usage:
    post_pr_review.py <pr-url-or-owner/repo#N> --event COMMENT|APPROVE|REQUEST_CHANGES \
        (--body TEXT | --body-file PATH) [--comments-file PATH] [--commit-id SHA] [--dry-run]

Inline comments file format (JSON array):
    [{"path": "src/app.py", "line": 42, "body": "CRITICAL: ...", "side": "RIGHT", "start_line": 38, "start_side": "RIGHT"}]

Exit codes:
    0  Posted successfully (or dry-run validated)
    1  GitHub CLI or API failure
    2  Invalid arguments, PR reference, or comments JSON
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

# GitHub CLI API calls normally finish in <5s; 30s bounds slow networks without hanging.
GH_TIMEOUT_SECONDS = 30
VALID_EVENTS = ("COMMENT", "APPROVE", "REQUEST_CHANGES")
VALID_SIDES = ("RIGHT", "LEFT")
SHORTHAND_RE = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#(\d+)$")
URL_PATH_RE = re.compile(r"^/([^/]+)/([^/]+)/pull/(\d+)(?:/.*)?$")


@dataclass(frozen=True)
class PrRef:
    owner: str
    repo: str
    number: int
    host: str | None = None


def parse_pr_ref(raw: str) -> PrRef:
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


def load_comments(path: Path) -> list[dict]:
    """Load and validate inline review comments."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"Could not read comments file '{path}': {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in comments file '{path}': {exc}") from exc

    if not isinstance(raw, list):
        raise ValueError("Comments file must contain a JSON array of comment objects.")

    validated: list[dict] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"Comment #{idx} must be a JSON object.")
        file_path = item.get("path")
        line = item.get("line")
        body = item.get("body")
        side = item.get("side", "RIGHT")
        start_line = item.get("start_line")
        start_side = item.get("start_side")

        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError(f"Comment #{idx} missing non-empty string 'path'.")
        if isinstance(line, bool) or not isinstance(line, int) or line <= 0:
            raise ValueError(f"Comment #{idx} 'line' must be a positive integer.")
        if not isinstance(body, str) or not body.strip():
            raise ValueError(f"Comment #{idx} missing non-empty string 'body'.")
        if side not in VALID_SIDES:
            raise ValueError(
                f"Comment #{idx} 'side' must be one of {', '.join(VALID_SIDES)}; got '{side}'."
            )

        comment: dict = {
            "path": file_path.strip(),
            "line": line,
            "side": side,
            "body": body,
        }
        if start_line is not None:
            if isinstance(start_line, bool) or not isinstance(start_line, int) or start_line <= 0:
                raise ValueError(f"Comment #{idx} 'start_line' must be a positive integer.")
            if start_line >= line:
                raise ValueError(
                    f"Comment #{idx} 'start_line' ({start_line}) must be < 'line' ({line})."
                )
            comment["start_line"] = start_line
            if start_side is not None:
                if start_side not in VALID_SIDES:
                    raise ValueError(
                        f"Comment #{idx} 'start_side' must be one of {', '.join(VALID_SIDES)}; got '{start_side}'."
                    )
                comment["start_side"] = start_side
        elif start_side is not None:
            raise ValueError(f"Comment #{idx} 'start_side' requires 'start_line'.")
        validated.append(comment)
    return validated


def post_review(ref: PrRef, payload: dict, dry_run: bool = False) -> dict:
    endpoint = f"repos/{ref.owner}/{ref.repo}/pulls/{ref.number}/reviews"
    if dry_run:
        return {"dry_run": True, "endpoint": endpoint, "host": ref.host, "payload": payload}

    cmd = ["gh", "api", "--method", "POST"]
    if ref.host:
        cmd.extend(["--hostname", ref.host])
    cmd.extend([endpoint, "--input", "-"])

    try:
        proc = subprocess.run(
            cmd,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT_SECONDS,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "gh CLI not found on PATH; install https://cli.github.com/"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"gh api timed out after {GH_TIMEOUT_SECONDS}s"
        ) from exc

    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip()
        hint = ""
        if "422" in detail:
            hint = (
                " Hint: 422 usually means an inline comment line is outside the PR diff "
                "or you tried to APPROVE/REQUEST_CHANGES on your own PR (use --event COMMENT)."
            )
        raise RuntimeError(f"gh api failed ({proc.returncode}): {detail}{hint}")

    try:
        response = json.loads(proc.stdout)
    except json.JSONDecodeError:
        response = {"raw_output": proc.stdout.strip()}

    return {
        "posted": True,
        "endpoint": endpoint,
        "review_id": response.get("id") if isinstance(response, dict) else None,
        "html_url": response.get("html_url") if isinstance(response, dict) else None,
        "state": response.get("state") if isinstance(response, dict) else None,
        "inline_comment_count": len(payload.get("comments") or []),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Post a GitHub PR review (summary + optional inline diff comments) via gh api."
    )
    parser.add_argument(
        "pr_ref",
        help="GitHub PR URL (https://github.com/owner/repo/pull/123) or shorthand (owner/repo#123)",
    )
    parser.add_argument(
        "--event",
        required=True,
        choices=VALID_EVENTS,
        help="GitHub review event type",
    )
    body_group = parser.add_mutually_exclusive_group(required=True)
    body_group.add_argument("--body", help="Review summary text")
    body_group.add_argument("--body-file", type=Path, help="Path to markdown file for review summary")
    parser.add_argument(
        "--comments-file",
        type=Path,
        help="Optional JSON file of inline comments: [{path, line, body, side?, start_line?, start_side?}]",
    )
    parser.add_argument("--commit-id", help="Optional commit SHA to anchor the review")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and print the API payload without calling gh",
    )
    args = parser.parse_args(argv)

    try:
        ref = parse_pr_ref(args.pr_ref)
        if args.body_file is not None:
            try:
                body = args.body_file.read_text(encoding="utf-8")
            except OSError as exc:
                raise ValueError(f"Could not read body file '{args.body_file}': {exc}") from exc
        else:
            body = args.body

        if not body or not body.strip():
            raise ValueError("Review body must not be empty.")

        payload: dict = {"event": args.event, "body": body}
        if args.commit_id:
            payload["commit_id"] = args.commit_id
        if args.comments_file is not None:
            comments = load_comments(args.comments_file)
            if comments:
                payload["comments"] = comments
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    try:
        result = post_review(ref, payload, dry_run=args.dry_run)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
