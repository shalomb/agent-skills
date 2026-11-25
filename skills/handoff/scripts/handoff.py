#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Write, list and load agent handoff documents.

Handoffs live in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/handoff/<repo>/, never
in the workspace or /tmp.

  handoff.py write --title T [--todo ID]... [--skills a,b] < body.md   -> prints path
  handoff.py load                    list this repo's handoffs, newest first
  handoff.py load N|FILENAME         print one, then a Reconcile block vs git state
"""

from __future__ import annotations

import argparse
from datetime import datetime
import os
from pathlib import Path
import re
import subprocess
import sys


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def repo_name() -> str:
    """Repo name, stable across worktrees (uses the common git dir)."""
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    if common:
        p = Path(common)
        return (p.parent if p.name == ".git" else p).name
    return Path.cwd().name


def handoff_dir() -> Path:
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache / "agent-skills" / "handoff" / repo_name()


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "handoff"


def cmd_write(args: argparse.Namespace) -> int:
    body = sys.stdin.read()
    d = handoff_dir()
    d.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    path = d / f"{now:%Y%m%d-%H%M%S-%f}-{slug(args.title)}.md"
    header = [
        f"# Handoff: {args.title}",
        "",
        f"- **Created:** {now:%Y-%m-%d %H:%M:%S}",
        f"- **Repo:** {repo_name()}",
        f"- **Worktree:** {git('rev-parse', '--show-toplevel') or Path.cwd()}",
        f"- **Branch:** {git('branch', '--show-current') or '(detached)'}",
        f"- **HEAD:** {git('rev-parse', '--short', 'HEAD') or '(none)'}",
        f"- **Todo ids:** {', '.join(args.todo) or '(none)'}",
        f"- **Suggested skills:** {args.skills or '(none)'}",
        "",
        "---",
        "",
    ]
    path.write_text("\n".join(header) + body, encoding="utf-8")
    print(path)
    return 0


def listing() -> list[Path]:
    d = handoff_dir()
    return sorted(d.glob("*.md"), reverse=True) if d.is_dir() else []


def field(text: str, name: str) -> str:
    m = re.search(rf"^- \*\*{re.escape(name)}:\*\* (.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def reconcile(text: str) -> str:
    rec_branch, rec_head = field(text, "Branch"), field(text, "HEAD")
    cur_branch = git("branch", "--show-current") or "(detached)"
    cur_head = git("rev-parse", "--short", "HEAD") or "(none)"
    lines = ["", "---", "", "## Reconcile (recorded vs now)", ""]
    lines.append(f"- Branch: recorded `{rec_branch}`, now `{cur_branch}`"
                 + ("" if rec_branch == cur_branch else "  **DIFFERS**"))
    lines.append(f"- HEAD: recorded `{rec_head}`, now `{cur_head}`")
    if rec_head and rec_head != cur_head:
        since = git("rev-list", "--count", f"{rec_head}..HEAD")
        lines.append(f"- Commits since handoff: {since or 'unknown (recorded HEAD not reachable)'}")
    dirty = git("status", "--short")
    lines.append(f"- Working tree: {'clean' if not dirty else 'dirty'}")
    lines += [f"    {l}" for l in dirty.splitlines()[:20]]
    ids = [i for i in field(text, "Todo ids").split(", ") if i and i != "(none)"]
    if ids:
        lines.append(f"- Todo ids to re-check with `todo`: {', '.join(ids)}")
    return "\n".join(lines) + "\n"


def cmd_load(args: argparse.Namespace) -> int:
    items = listing()
    if not items:
        print(f"No handoffs for {repo_name()} in {handoff_dir()}")
        return 0
    if args.which is None:
        print(f"Handoffs for {repo_name()} ({handoff_dir()}), newest first:")
        for i, p in enumerate(items, 1):
            first = p.read_text(encoding="utf-8").splitlines()[0].removeprefix("# ")
            print(f"{i}. {p.name}  {first}")
        return 0
    if args.which.isdigit() and 1 <= int(args.which) <= len(items):
        path = items[int(args.which) - 1]
    else:
        match = [p for p in items if p.name == args.which or args.which in p.name]
        if not match:
            print(f"No handoff matches {args.which!r}", file=sys.stderr)
            return 1
        path = match[0]
    text = path.read_text(encoding="utf-8")
    print(text, end="" if text.endswith("\n") else "\n")
    print(reconcile(text), end="")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("--title", required=True)
    w.add_argument("--todo", action="append", default=[])
    w.add_argument("--skills", default="")
    w.set_defaults(fn=cmd_write)
    l = sub.add_parser("load")
    l.add_argument("which", nargs="?")
    l.set_defaults(fn=cmd_load)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
