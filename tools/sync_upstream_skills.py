#!/usr/bin/env python3
"""Sync upstream agent skills into an XDG cache directory.

Default upstream: https://github.com/mattpocock/skills.git
Default target: ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, Optional

DEFAULT_UPSTREAM_URL = "https://github.com/mattpocock/skills.git"
DEFAULT_SUBDIR = "mattpocock"


def get_cache_dir(subdir: str = DEFAULT_SUBDIR) -> Path:
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    if xdg_cache:
        base = Path(xdg_cache)
    else:
        base = Path.home() / ".cache"
    return base / "agent-skills" / subdir


def sync_upstream_repo(
    url: str = DEFAULT_UPSTREAM_URL,
    dest_dir: Optional[Path] = None,
    branch: str = "main",
    depth: int = 1,
) -> Dict[str, Any]:
    dest = dest_dir or get_cache_dir()

    if not (dest / ".git").is_dir():
        dest.parent.mkdir(parents=True, exist_ok=True)
        clone_cmd = [
            "git",
            "clone",
            "--branch",
            branch,
            "--depth",
            str(depth),
            url,
            str(dest),
        ]
        proc = subprocess.run(clone_cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            return {
                "ok": False,
                "action": "clone",
                "error": proc.stderr.strip() or proc.stdout.strip(),
            }
        action = "cloned"
    else:
        # Fetch and fast-forward
        fetch_cmd = ["git", "-C", str(dest), "fetch", "--depth", str(depth), "origin", branch]
        proc = subprocess.run(fetch_cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            return {
                "ok": False,
                "action": "fetch",
                "error": proc.stderr.strip() or proc.stdout.strip(),
            }
        reset_cmd = ["git", "-C", str(dest), "reset", "--hard", f"origin/{branch}"]
        proc = subprocess.run(reset_cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            return {
                "ok": False,
                "action": "reset",
                "error": proc.stderr.strip() or proc.stdout.strip(),
            }
        action = "updated"

    # Get commit sha
    rev_cmd = ["git", "-C", str(dest), "rev-parse", "HEAD"]
    proc = subprocess.run(rev_cmd, capture_output=True, text=True)
    head_sha = proc.stdout.strip() if proc.returncode == 0 else "unknown"

    return {
        "ok": True,
        "action": action,
        "path": str(dest),
        "commit": head_sha,
    }


def main():
    parser = argparse.ArgumentParser(description="Sync upstream skills repository into XDG cache")
    parser.add_argument("--url", default=DEFAULT_UPSTREAM_URL, help="Upstream git repository URL")
    parser.add_argument("--branch", default="main", help="Git branch to track")
    parser.add_argument("--dest", help="Destination cache directory")
    parser.add_argument("--check", action="store_true", help="Check status without modifying")
    args = parser.parse_args()

    dest = Path(args.dest) if args.dest else get_cache_dir()

    if args.check:
        if not (dest / ".git").is_dir():
            print(f"Missing: {dest}")
            sys.exit(1)
        proc = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"], capture_output=True, text=True)
        sha = proc.stdout.strip() if proc.returncode == 0 else "unknown"
        print(f"Cached: {dest} (commit {sha[:8]})")
        sys.exit(0)

    res = sync_upstream_repo(url=args.url, dest_dir=dest, branch=args.branch)
    if not res["ok"]:
        print(f"Error ({res['action']}): {res.get('error')}", file=sys.stderr)
        sys.exit(1)

    print(f"  ✓ Upstream skills {res['action']}: {res['path']} ({res['commit'][:8]})")


if __name__ == "__main__":
    main()
