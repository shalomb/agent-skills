#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Facts and safe deletions for /polish and /land. Judgement (conflicts, red CI) stays with the agent.

Usage:
  land.py overlap [--base REF] [--no-gh]     other unmerged work touching this branch's files
  land.py plan    [TARGET] [--base REF] [--no-gh]   route, landed?, what cleanup is safe, preflight checks
  land.py cleanup [TARGET] [--apply] [--no-gh]      dry-run by default; --apply runs from the main checkout

TARGET defaults to HEAD. A name is tried as a worktree directory, a branch, a PR number, then a PR URL.

plan runs every executable in $LANDING_PREFLIGHT_DIR (default ${XDG_CONFIG_HOME:-~/.config}/landing/preflight.d)
and reports their verdict as `preflight`. A check that cannot run or answer properly blocks.

All output is one JSON object on stdout.
Exit codes: 0 ok, 1 blocked (cleanup --apply refused), 2 usage or git error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


PREFLIGHT_TIMEOUT = 30  # seconds per check


def emit(obj: Any) -> None:
    print(json.dumps(obj, indent=2))


def sh(*args: str, cwd: str | None = None, check: bool = True) -> str:
    r = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip() if r.returncode == 0 else ""


def ok(*args: str, cwd: str | None = None) -> bool:
    return subprocess.run(list(args), cwd=cwd, capture_output=True).returncode == 0


def git(*args: str, cwd: str | None = None, check: bool = True) -> str:
    return sh("git", *args, cwd=cwd, check=check)


# ---------- pure decisions ----------

def choose_route(f: dict[str, Any]) -> dict[str, str]:
    """direct only for a private repo you own, main unprotected, no PR template, no open PR."""
    if f.get("open_pr"):
        return {"route": "pr", "why": f"open PR #{f['open_pr']}"}
    if f.get("host") != "github":
        return {"route": "direct", "why": "non-GitHub remote"}
    if None in (f.get("private"), f.get("owner"), f.get("me")):
        return {"route": "unknown", "why": "could not read repo facts from gh; decide by repo norms"}
    if not f["private"]:
        return {"route": "pr", "why": "public repo"}
    if f["owner"] != f["me"]:
        return {"route": "pr", "why": f"owned by {f['owner']}, not you"}
    if f.get("protected"):
        return {"route": "pr", "why": "default branch is protected"}
    if f.get("pr_template"):
        return {"route": "pr", "why": "repo has a PR template / contribution guide"}
    return {"route": "direct", "why": "private repo you own, unprotected default branch"}


def cleanup_actions(*, branch: str | None, worktree: str | None, main_checkout: str | None, ancestor: bool,
                    pr_merged: bool, dirty: bool, remote_branch: bool, landed: bool,
                    local_branch: bool = True) -> list[dict[str, Any]]:
    """Deletions that are safe for this work only. Never the main checkout, never a dirty tree."""
    if not landed or dirty or not branch:
        return []
    acts: list[dict[str, Any]] = []
    if worktree and worktree != main_checkout:
        acts.append({"kind": "worktree", "target": worktree, "cmd": ["git", "worktree", "remove", worktree]})
    if local_branch and ancestor:
        acts.append({"kind": "branch", "target": branch, "cmd": ["git", "branch", "-d", branch]})
    elif local_branch and pr_merged:
        acts.append({"kind": "branch", "target": branch, "cmd": ["git", "branch", "-D", branch],
                     "why": "PR merged (squash/rebase): commits are not ancestors"})
    if remote_branch:
        acts.append({"kind": "remote-branch", "target": branch, "cmd": ["git", "push", "origin", "--delete", branch]})
    if not acts:
        return []
    acts.append({"kind": "prune", "target": "", "cmd": ["git", "worktree", "prune"]})
    acts.append({"kind": "prune", "target": "", "cmd": ["git", "fetch", "--prune", "-q"]})
    return acts


# ---------- facts ----------

def default_branch() -> str:
    ref = git("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD", check=False)
    if ref:
        return ref.removeprefix("origin/")
    for b in ("main", "master"):
        if ok("git", "rev-parse", "--verify", "-q", f"refs/remotes/origin/{b}"):
            return b
    return "main"


def worktrees() -> list[dict[str, str]]:
    out, cur = [], {}
    for line in git("worktree", "list", "--porcelain").splitlines() + [""]:
        if not line:
            if cur:
                out.append(cur)
            cur = {}
        elif line.startswith("worktree "):
            cur["path"] = line[9:]
        elif line.startswith("branch "):
            cur["branch"] = line[7:].removeprefix("refs/heads/")
        elif line == "bare":
            cur["bare"] = "yes"
    return out


def changed_files(base: str, ref: str) -> set[str]:
    mb = git("merge-base", base, ref, check=False)
    return set(git("diff", "--name-only", mb, ref).splitlines()) if mb else set()


def gh_json(*args: str) -> Any:
    if not shutil.which("gh"):
        return None
    out = sh("gh", *args, check=False)
    try:
        return json.loads(out) if out else None
    except json.JSONDecodeError:
        return None


def origin_host() -> str:
    url = git("remote", "get-url", "origin", check=False)
    return "github" if "github.com" in url else ("none" if not url else "other")


def merged_into(pr: dict[str, Any], default: str) -> bool:
    """A PR merged into another branch (stacked, backport) has not landed on the default branch."""
    return pr["state"] == "MERGED" and pr.get("baseRefName") == default


def merged_by(sha: str, prs: list[dict[str, Any]]) -> int | None:
    """The merged PR that contained this commit. A PR merged earlier under the same branch name proves nothing."""
    for p in prs:
        oid = p.get("headRefOid")
        if not oid:
            continue
        if sha == oid:
            return p["number"]
        if not ok("git", "cat-file", "-e", oid):  # e.g. "Update branch" on GitHub, never fetched here
            git("fetch", "-q", "origin", f"refs/pull/{p['number']}/head", check=False)
        if ok("git", "merge-base", "--is-ancestor", sha, oid):
            return p["number"]
    return None


def repo_facts(default: str, branch: str | None, use_gh: bool) -> dict[str, Any]:
    f: dict[str, Any] = {"host": origin_host(),
                         "private": None, "owner": None, "me": None, "protected": False, "open_pr": None,
                         "pr_merged": False, "merged_prs": [], "pr_template": pr_template()}
    if not use_gh or f["host"] != "github":
        return f
    r = gh_json("repo", "view", "--json", "visibility,owner,nameWithOwner")
    if r:
        f["private"] = r.get("visibility") != "PUBLIC"
        f["owner"] = (r.get("owner") or {}).get("login")
        prot = subprocess.run(["gh", "api", f"repos/{r['nameWithOwner']}/branches/{default}"],
                              capture_output=True, text=True)
        try:
            f["protected"] = bool(json.loads(prot.stdout).get("protected")) if prot.returncode == 0 else False
        except json.JSONDecodeError:
            pass
    me = gh_json("api", "user")
    f["me"] = me.get("login") if me else None
    if branch:
        prs = gh_json("pr", "list", "--head", branch, "--state", "all",
                      "--json", "number,state,headRefOid,baseRefName") or []
        for p in prs:
            if p["state"] == "OPEN":
                f["open_pr"] = p["number"]
            if merged_into(p, default):
                f["merged_prs"].append({"number": p["number"], "headRefOid": p.get("headRefOid")})
    return f


def pr_template() -> bool:
    top = Path(git("rev-parse", "--show-toplevel"))
    cands = [".github/pull_request_template.md", ".github/PULL_REQUEST_TEMPLATE.md", "docs/pull_request_template.md",
             ".github/PULL_REQUEST_TEMPLATE"]
    if any((top / c).exists() for c in cands):
        return True
    contrib = next((top / c for c in ("CONTRIBUTING.md", ".github/CONTRIBUTING.md") if (top / c).is_file()), None)
    return bool(contrib and "pull request" in contrib.read_text(errors="ignore").lower())


PR_URL = re.compile(r"^https?://[^/]+/([^/]+/[^/]+)/pull/\d+")


def branch_ref(branch: str) -> str | None:
    """The local branch, else origin's copy of it."""
    for ref in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
        if ok("git", "rev-parse", "--verify", "-q", ref):
            return ref
    return None


def resolve_target(name: str, use_gh: bool, default: str) -> dict[str, Any]:
    """Name -> worktree and/or branch. Cleanup deletes what this returns, so anything unclear is an error."""
    wts = [w for w in worktrees() if "bare" not in w]

    def on_branch(kind: str, branch: str, **extra: Any) -> dict[str, Any]:
        path = next((w["path"] for w in wts if w.get("branch") == branch), None)
        return {"name": name, "kind": kind, "branch": branch, "worktree": path, **extra}

    named = [w for w in wts if name == w["path"] or name == Path(w["path"]).name]
    is_branch = branch_ref(name) is not None
    if len(named) > 1 or (named and is_branch and named[0].get("branch") != name):
        found = [f"worktree {w['path']} ({w.get('branch', 'detached')})" for w in named]
        raise RuntimeError(f"{name} is ambiguous: {', '.join(found + ([f'branch {name}'] if is_branch else []))}")
    if named:
        return {"name": name, "kind": "worktree", "branch": named[0].get("branch"), "worktree": named[0]["path"]}
    if is_branch:
        return on_branch("branch", name)

    number, url = re.fullmatch(r"#?(\d+)", name), PR_URL.match(name)
    if not number and not url:
        raise RuntimeError(f"no worktree, branch or PR named {name}")
    if not use_gh:
        raise RuntimeError(f"{name}: a PR target needs gh")
    pr = gh_json("pr", "view", number[1] if number else name,
                 "--json", "number,state,headRefName,headRefOid,baseRefName,isCrossRepository,url")
    if not pr:
        raise RuntimeError(f"gh could not read PR {name}")
    if url:
        here = (gh_json("repo", "view", "--json", "nameWithOwner") or {}).get("nameWithOwner", "")
        if url[1].lower() != here.lower():
            raise RuntimeError(f"PR {name} belongs to {url[1]}, not {here or 'this repo'}")
    if pr["isCrossRepository"]:
        # its branch lives in the fork; a branch of the same name here is other work
        raise RuntimeError(f"PR #{pr['number']} comes from a fork: merge it with gh, there is nothing here to clean up")
    return on_branch("pr", pr["headRefName"], pr=pr["number"], merged=merged_into(pr, default),
                     headRefOid=pr.get("headRefOid"))


FOLD = re.compile(r"^(fixup!|squash!|amend!)|\bwip\b", re.IGNORECASE)


def fold_candidates(base: str, head: str = "HEAD") -> list[dict[str, str]]:
    """Commits /polish must fold into the change they fix: fixup!/squash!/amend! and WIP subjects."""
    log = git("log", "--reverse", "--format=%H %s", f"{base}..{head}", check=False)
    rows = (line.split(" ", 1) for line in log.splitlines() if " " in line)
    return [{"sha": sha, "subject": subj} for sha, subj in rows if FOLD.search(subj)]


def main_worktree(default: str) -> str | None:
    """The primary checkout. A bare repo has none, so use the worktree of the default branch, if there is one."""
    first, *rest = worktrees()
    if "bare" not in first:
        return first["path"]
    return next((w["path"] for w in rest if w.get("branch") == default), None)


def plan(base: str | None, use_gh: bool, name: str | None = None) -> dict[str, Any]:
    git("fetch", "-q", "origin", check=False)
    default = default_branch()
    base = base or f"origin/{default}"
    main_checkout = main_worktree(default)
    target = resolve_target(name, use_gh, default) if name else None
    if target and target["worktree"]:
        if not Path(target["worktree"]).is_dir():
            raise RuntimeError(f"worktree {target['worktree']} is registered but missing: run git worktree prune")
        os.chdir(target["worktree"])
    if target and not target["worktree"]:
        # no checkout: read the branch by ref, and never report the caller's own tree as the target's
        here, branch, dirty = None, target["branch"], False
        ref = branch_ref(branch)
        head = git("rev-parse", ref) if ref else None
    else:
        here = git("rev-parse", "--show-toplevel")
        branch = git("branch", "--show-current") or None
        head = git("rev-parse", "HEAD")
        dirty = bool(git("status", "--porcelain"))
    on_default = branch == default
    ahead = int(git("rev-list", "--count", f"{base}..{head}")) if head else 0
    behind = int(git("rev-list", "--count", f"{head}..{base}")) if head else 0
    facts = repo_facts(default, None if on_default else branch, use_gh)
    if target and target.get("merged") and target["pr"] not in [p["number"] for p in facts["merged_prs"]]:
        facts["merged_prs"].append({"number": target["pr"], "headRefOid": target["headRefOid"]})
    if head:
        facts["merged_pr"] = merged_by(head, facts["merged_prs"])
        facts["pr_merged"] = facts["merged_pr"] is not None
    else:  # the merged PR's branch is already gone
        facts["pr_merged"] = bool(target and target.get("merged"))
    ancestor = bool(head) and ok("git", "merge-base", "--is-ancestor", head, base)
    landed = ancestor or facts["pr_merged"]
    tip = (git("ls-remote", "origin", f"refs/heads/{branch}", check=False).split() or [None])[0] \
        if branch and not on_default else None
    remote_landed = bool(tip) and (ok("git", "merge-base", "--is-ancestor", tip, base)
                                   or merged_by(tip, facts["merged_prs"]) is not None)
    blocked, warnings = [], []
    if landed and tip and not remote_landed:
        warnings.append(f"origin/{branch} has commits that have not landed: it is kept")
    if dirty:
        blocked.append(f"dirty working tree in {here}: commit or ask; never stash silently")
    cleanup = [] if on_default else cleanup_actions(
        branch=branch, worktree=here, main_checkout=main_checkout, ancestor=ancestor,
        pr_merged=facts["pr_merged"], dirty=dirty, remote_branch=remote_landed, landed=landed,
        local_branch=bool(branch) and ok("git", "rev-parse", "--verify", "-q", f"refs/heads/{branch}"))
    status = ("nothing to land" if on_default and not ahead and not dirty
              else "landed" if landed and not on_default else "to land")
    return {"target": target, "branch": branch, "default": default, "base": base, "head": head, "on_default": on_default,
            "status": status, "fold": fold_candidates(base, head) if head else [],
            "worktree": here, "main_checkout": main_checkout, "dirty": dirty, "ahead": ahead, "behind": behind,
            "landed": landed, "repo": facts, **choose_route(facts), "cleanup": cleanup, "blocked": blocked,
            "warnings": warnings}


# ---------- preflight: user-installed checks ----------

def preflight_dir() -> Path:
    if env := os.environ.get("LANDING_PREFLIGHT_DIR"):
        return Path(env)
    config = os.environ.get("XDG_CONFIG_HOME", "")
    base = Path(config) if os.path.isabs(config) else Path.home() / ".config"
    return base / "landing" / "preflight.d"


def run_check(path: Path, payload: dict[str, Any], cwd: str) -> dict[str, list[str]]:
    """One check's verdict. Raises RuntimeError with the reason when there is none to trust."""
    # files, not pipes: a grandchild that keeps stdout open cannot keep us waiting
    with tempfile.TemporaryFile() as stdin, tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        stdin.write(json.dumps(payload).encode())
        stdin.seek(0)
        try:
            proc = subprocess.Popen([str(path.absolute())], cwd=cwd, stdin=stdin, stdout=stdout, stderr=stderr,
                                    start_new_session=True)
        except OSError as e:
            raise RuntimeError(f"could not run: {e.strerror}") from e
        try:
            code = proc.wait(PREFLIGHT_TIMEOUT)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if proc.returncode is None:  # timed out or interrupted: take the whole process group down
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        stdout.seek(0)
        stderr.seek(0)
        out, err = stdout.read(), stderr.read().decode(errors="replace").strip()

    def failed(reason: str) -> RuntimeError:
        return RuntimeError(f"{reason}: {err.splitlines()[-1]}" if err else reason)

    if code is None:
        raise failed(f"timed out after {PREFLIGHT_TIMEOUT}s")
    if code:
        raise failed(f"exit {code}")
    if not out.strip():
        raise failed("no output")
    try:
        verdict = json.loads(out)
    except ValueError as e:
        raise failed("invalid JSON") from e
    keys = ("blocked", "warnings")
    if not (isinstance(verdict, dict) and all(
            isinstance(verdict.get(k), list) and all(isinstance(m, str) for m in verdict[k]) for k in keys)):
        raise failed("wrong types, expected blocked and warnings as lists of strings")
    return {k: verdict[k] for k in keys}


def preflight(p: dict[str, Any]) -> dict[str, Any]:
    """Run the installed checks against the target of plan `p`. Fails closed."""
    folder = preflight_dir()
    res: dict[str, Any] = {"status": "none", "dir": str(folder), "checks": [], "blocked": [], "warnings": []}

    def block(reason: str) -> dict[str, Any]:
        res["status"] = "blocked"
        res["blocked"].append(reason)
        return res

    if not os.path.lexists(folder):
        return res
    if p["status"] != "to land":  # before anything can block: a landed branch must stay free to clean up
        res["status"] = "skipped"
        return res
    paths = [w["path"] for w in worktrees()]
    if any(folder.resolve().is_relative_to(Path(x).resolve()) for x in paths):
        return block(f"{folder} is inside the repository: its checks are not run")
    try:
        entries = sorted(folder.iterdir())
    except OSError as e:
        return block(f"cannot read {folder}: {e.strerror}")

    checks, dangling = [], []
    for e in entries:
        if e.name.startswith(".") or e.is_dir():
            continue
        if not e.exists():
            dangling.append(e.name)
        elif e.is_file() and not os.access(e, os.X_OK):
            res["warnings"].append(f"{e.name}: not executable, skipped")
        else:
            checks.append(e)
    if not checks and not dangling:
        return res

    res["status"] = "passed"
    for name in dangling:
        block(f"{name}: dangling symlink, the check cannot run")
    repo = next(x for x in (p["main_checkout"], p["worktree"], *paths) if x and os.path.isdir(x))
    payload = {"branch": p["branch"], "base": p["base"], "worktree": p["worktree"], "repo": repo}
    for check in checks:
        res["checks"].append(check.name)
        try:
            verdict = run_check(check, payload, p["worktree"] or repo)
        except RuntimeError as e:
            block(f"{check.name}: {e}")
            continue
        res["warnings"] += [f"{check.name}: {m}" for m in verdict["warnings"]]
        for m in verdict["blocked"]:
            block(f"{check.name}: {m}")
    return res


def overlap(base: str | None, use_gh: bool) -> dict[str, Any]:
    git("fetch", "-q", "origin", check=False)
    base = base or f"origin/{default_branch()}"
    mine = changed_files(base, "HEAD")
    me = git("branch", "--show-current")
    wt_of = {w.get("branch"): w["path"] for w in worktrees()}
    hits = []
    for b in git("for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines():
        # skip merged work and work my branch already contains
        if b == me or ok("git", "merge-base", "--is-ancestor", b, base) or ok("git", "merge-base", "--is-ancestor", b, "HEAD"):
            continue
        # parallel edits only: what each side changed since they split, not shared ancestry
        split = git("merge-base", "HEAD", b, check=False)
        if not split:
            continue
        ours = mine & set(git("diff", "--name-only", split, "HEAD").splitlines())
        shared = sorted(ours & set(git("diff", "--name-only", split, b).splitlines()))
        if shared:
            hits.append({"branch": b, "worktree": wt_of.get(b), "shared": shared})
    prs = []
    if use_gh:
        for p in gh_json("pr", "list", "--state", "open", "--json", "number,title,headRefName,files") or []:
            if p["headRefName"] == me:
                continue
            shared = sorted(mine & {x["path"] for x in p.get("files") or []})
            if shared:
                prs.append({"pr": p["number"], "title": p["title"], "branch": p["headRefName"], "shared": shared})
    return {"branch": me, "base": base, "files": sorted(mine), "overlaps": hits, "prs": prs}


def cleanup(apply: bool, use_gh: bool, name: str | None = None) -> tuple[dict[str, Any], int]:
    p = plan(None, use_gh, name)
    blocked = list(p["blocked"])
    if p["on_default"]:
        blocked.append("on the default branch: nothing to clean up")
    elif not p["landed"] and p["repo"]["merged_prs"]:
        n = p["repo"]["merged_prs"][0]["number"]
        blocked.append(f"{p['branch']} has commits made after PR #{n} was merged: land them first")
    elif not p["landed"]:
        blocked.append(f"{p['branch']} not landed: {p['base']} does not contain {(p['head'] or 'it')[:12]} and no merged PR")
    res = {"applied": False, "actions": p["cleanup"], "blocked": blocked, "warnings": p["warnings"],
           "done": []}
    if not apply or blocked:
        return res, (1 if apply and blocked else 0)
    stay = p["main_checkout"] or worktrees()[0]["path"]  # never inside the worktree being removed
    os.chdir(stay)
    for a in p["cleanup"]:
        r = subprocess.run(a["cmd"], capture_output=True, text=True)
        res["done"].append({**a, "ok": r.returncode == 0, "err": r.stderr.strip()})
    res["applied"] = True
    res["cd"] = stay
    return res, (0 if all(d["ok"] for d in res["done"]) else 1)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("overlap", "plan", "cleanup"):
        s = sub.add_parser(name)
        s.add_argument("--no-gh", action="store_true", help="skip GitHub lookups")
        if name != "overlap":
            s.add_argument("target", nargs="?", help="worktree, branch, PR number or PR URL (default HEAD)")
        if name != "cleanup":
            s.add_argument("--base", help="compare against REF (default origin/<default branch>)")
        else:
            s.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "overlap":
            emit(overlap(a.base, not a.no_gh))
            return 0
        if a.cmd == "plan":
            p = plan(a.base, not a.no_gh, a.target)
            emit({**p, "preflight": preflight(p)})  # here, not in plan(): cleanup must not run the checks
            return 0
        res, code = cleanup(a.apply, not a.no_gh, a.target)
        emit(res)
        return code
    except RuntimeError as e:
        emit({"error": str(e)})
        return 2


if __name__ == "__main__":
    sys.exit(main())
