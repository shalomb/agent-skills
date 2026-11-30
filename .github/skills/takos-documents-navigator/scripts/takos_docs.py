#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Locate, list, search and read TakOS controlled docs (or skill-authoring docs).

Local clone first (case-insensitive discovery, verified by git remote), then `gh api`.
Nothing is hardcoded about *which* docs exist: every call walks the live tree.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote


class GhError(RuntimeError):
    pass


class NoSource(RuntimeError):
    pass


@dataclass(frozen=True)
class Target:
    name: str
    repo: str  # owner/name on GitHub
    prefix: str  # subtree that holds the docs ("" = whole repo)
    env: str  # env var overriding the local checkout path
    globs: tuple[str, ...]  # case-insensitive globs, relative to $HOME, for candidate checkouts
    include: tuple[str, ...] = ()  # top-level dirs to keep ("" = all)


GOVERNANCE = Target(
    "governance", "oneTakeda/takos-governance", "controlled-docs", "TAKOS_GOVERNANCE_DIR", ("onetakeda*/*",)
)
AGENT_SKILLS = Target(
    "authoring",
    "shalomb/agent-skills",
    "",
    "AGENT_SKILLS_DIR",
    ("*/agent-skills/.worktrees/*", "*/agent-skills", "agent-skills/.worktrees/*", "agent-skills"),
    include=("docs", "skills"),
)
TARGETS = {"governance": GOVERNANCE, "authoring": AGENT_SKILLS}


# ---- helpers ---------------------------------------------------------------


def _keep(rel: str, include: tuple[str, ...]) -> bool:
    parts = rel.split("/")
    if not rel.lower().endswith(".md") or any(p.startswith(".") for p in parts):
        return False
    return not include or parts[0] in include


def ci_glob(base: Path, pattern: str) -> list[Path]:
    """Case-insensitive glob; `.name` components are matched literally-insensitively too."""
    level = [base]
    for part in pattern.split("/"):
        nxt = []
        for d in level:
            try:
                kids = sorted(d.iterdir())
            except OSError:
                continue
            nxt += [k for k in kids if fnmatch.fnmatchcase(k.name.lower(), part.lower()) and k.is_dir()]
        level = nxt
    return level


def _remotes(repo_dir: Path) -> str:
    r = subprocess.run(
        ["git", "-C", str(repo_dir), "config", "--get-regexp", r"^remote\..*\.url$"], capture_output=True, text=True
    )
    return r.stdout.lower()


def _remote_matches(repo_dir: Path, slug: str) -> bool:
    return re.search(rf"[/:]{re.escape(slug.lower())}(\.git)?\s*$", _remotes(repo_dir), re.M) is not None


def _title(text: str) -> str:
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if m:
        t = re.search(r'^title:\s*"?(.*?)"?\s*$', m.group(1), re.M)
        if t:
            return t.group(1)
    return ""


@dataclass(frozen=True)
class Hit:
    path: str
    why: str


# ---- sources ---------------------------------------------------------------


class LocalSource:
    mode = "local"

    def __init__(self, root: Path, include: tuple[str, ...] = ()):
        self.root, self.include = Path(root), include

    def list(self) -> list[str]:
        out = (p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        return sorted(r for r in out if _keep(r, self.include))

    def read(self, path: str) -> str:
        p = (self.root / path).resolve()
        if not p.is_relative_to(self.root.resolve()):
            raise ValueError(f"path escapes docs root: {path}")
        return p.read_text(errors="replace")

    def body_hits(self, query: str) -> list[str]:
        terms = query.lower().split()
        return [r for r in self.list() if all(t in self.read(r).lower() for t in terms)]


class GhSource:
    mode = "gh"

    def __init__(self, repo: str, prefix: str, gh, include: tuple[str, ...] = ()):
        self.repo, self.prefix, self.gh, self.include = repo, prefix.strip("/"), gh, include
        self._list: list[str] | None = None

    def _strip(self, path: str) -> str | None:
        if not self.prefix:
            return path
        return path[len(self.prefix) + 1 :] if path.startswith(self.prefix + "/") else None

    def _walk(self, path: str) -> list[str]:
        endpoint = f"repos/{self.repo}/contents" + (f"/{quote(path)}" if path else "")
        out = []
        for e in json.loads(self.gh([endpoint])):
            out += self._walk(e["path"]) if e["type"] == "dir" else [e["path"]]
        return out

    def list(self) -> list[str]:
        if self._list is None:
            tree = json.loads(self.gh([f"repos/{self.repo}/git/trees/HEAD?recursive=1"]))
            if tree.get("truncated"):  # tree too big for one call: walk directories instead
                paths = self._walk(self.prefix)
            else:
                paths = [e["path"] for e in tree["tree"] if e["type"] == "blob"]
            rel = (self._strip(p) for p in paths)
            self._list = sorted(r for r in rel if r is not None and _keep(r, self.include))
        return self._list

    def read(self, path: str) -> str:
        full = f"{self.prefix}/{path}" if self.prefix else path
        return self.gh([f"repos/{self.repo}/contents/{quote(full)}", "-H", "Accept: application/vnd.github.raw"])

    def body_hits(self, query: str) -> list[str]:
        q = quote(query) + f"+repo:{self.repo}" + (f"+path:{self.prefix}" if self.prefix else "")
        try:
            items = json.loads(self.gh([f"search/code?q={q}&per_page=50"]))["items"]
        except (GhError, KeyError, ValueError):
            return []  # search is best-effort (rate limits, index lag); tree match still works
        known = set(self.list())
        return [r for r in (self._strip(i["path"]) for i in items) if r in known]


def search(src, query: str) -> list[Hit]:
    terms = query.lower().split()
    hits = {}
    for r in src.list():
        if all(t in r.lower() for t in terms):
            hits[r] = "path"
    if isinstance(src, LocalSource):  # titles are free locally
        for r in src.list():
            if r not in hits and all(t in (r + " " + _title(src.read(r))).lower() for t in terms):
                hits[r] = "title"
    for r in src.body_hits(query):
        hits.setdefault(r, "content")
    return [Hit(p, w) for p, w in hits.items()]


# ---- discovery -------------------------------------------------------------


def find_local(target: Target, home: Path | None = None, env=None) -> LocalSource | None:
    home = Path(home) if home else Path.home()
    env = os.environ if env is None else env
    if env.get(target.env):
        candidates = [Path(env[target.env]).expanduser()]
    else:
        candidates = [c for g in target.globs for c in ci_glob(home, g)]
    # several clones/worktrees may share a remote: prefer the canonically named one
    canonical = {target.repo.split("/")[1].lower(), "main", "master"}
    candidates.sort(key=lambda c: c.name.lower() not in canonical)
    for c in candidates:
        root = c / target.prefix if target.prefix else c
        if root.is_dir() and _remote_matches(c, target.repo):
            return LocalSource(root, target.include)
    return None


def real_gh(args: list[str]) -> str:
    try:
        r = subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise GhError(str(e)) from e
    if r.returncode:
        raise GhError(r.stderr.strip() or f"gh exited {r.returncode}")
    return r.stdout


def resolve(target: Target, home=None, env=None, gh=real_gh):
    local = find_local(target, home, env)
    if local:
        return local
    src = GhSource(target.repo, target.prefix, gh, target.include)
    try:
        src.list()
    except (GhError, ValueError) as e:
        raise NoSource(
            f"No local checkout of {target.repo} and gh failed ({e}). Use the GitHub MCP server instead: "
            f"get_file_contents(owner/repo={target.repo}, path='{target.prefix}') to walk directories, "
            f"search_code(q='repo:{target.repo} path:{target.prefix} <terms>') to search."
        ) from e
    return src


# ---- CLI -------------------------------------------------------------------


def main(argv=None, home=None, env=None, gh=real_gh) -> int:
    ap = argparse.ArgumentParser(prog="takos_docs")
    ap.add_argument(
        "--target",
        choices=TARGETS,
        default="governance",
        help="governance = TakOS controlled docs; authoring = skills/docs authoring repo",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("locate")
    sub.add_parser("list").add_argument("--match", default="")
    sub.add_parser("search").add_argument("query")
    sub.add_parser("read").add_argument("path")
    a = ap.parse_args(argv)
    try:
        src = resolve(TARGETS[a.target], home, env, gh)
        if a.cmd == "read":
            sys.stdout.write(src.read(a.path))
            return 0
        base = {
            "target": a.target,
            "mode": src.mode,
            "where": str(src.root) if src.mode == "local" else f"gh:{src.repo}/{src.prefix}",
        }
        if a.cmd == "locate":
            out = base
        elif a.cmd == "list":
            out = {**base, "files": [f for f in src.list() if a.match.lower() in f.lower()]}
        else:
            out = {**base, "hits": [h.__dict__ for h in search(src, a.query)]}
        print(json.dumps(out, indent=2))
        return 0
    except NoSource as e:
        print(str(e), file=sys.stderr)
        return 2
    except (GhError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
