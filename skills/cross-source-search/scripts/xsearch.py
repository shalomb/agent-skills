#!/usr/bin/env python3
"""Search terms across disk, GitHub and Jira at the same time.

Usage: xsearch.py TERM [TERM|+TERM ...] [--sources disk,github,jira] [--org ORG]
                       [--jira-projects KEY,KEY] [--limit N] [--timeout S]

GitHub needs an org (--org or $XSEARCH_GITHUB_ORG) and Jira needs project keys
(--jira-projects or $XSEARCH_JIRA_PROJECTS). An unconfigured source is skipped
with a note on stderr.

Several terms must all match. A term that starts with + is mandatory: disk hits
without it are dropped. A lone Jira key (ABC-12) or GitHub reference (#12 or
owner/repo#12) is looked up directly, not searched.

Every source uses an index, not a crawl:
  disk    plocate -i (the locate database: file and folder NAMES, not contents);
          noise dropped, ranked by name match then nearness, then cut to --limit
  github  gh api search/issues, org-scoped, server side (issues and PRs)
  jira    jira issue list -q 'text ~ "TERM"', one call per project

Each hit is printed as "[source] line". A missing tool or a failing source is
reported on stderr and does not stop the other sources. Standard library only.

Exit codes: 0 searched (also when a source fails or finds nothing); 2 bad arguments.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

SOURCES = ("disk", "github", "jira")
# No built-in org or Jira projects: configure them per user or per repo.
ORG_ENV = "XSEARCH_GITHUB_ORG"
JIRA_ENV = "XSEARCH_JIRA_PROJECTS"
MAX_LIMIT = 100  # GitHub per_page and Jira page size maximum
DISK_FETCH = 2000  # ask plocate for many hits; rank and cut in Python
NOISE_DIRS = {".git", "node_modules", "dist", "target", "build", "coverage", ".venv",
              "venv", "site-packages", "__pycache__", ".tox", ".mypy_cache",
              ".pytest_cache", ".ruff_cache", ".terraform", ".next", ".gradle", ".m2",
              ".npm", ".idea", ".direnv"}
GH_JQ = ('.items[] | "\\(.repository_url | split("/") | last)#\\(.number) '
         '\\(.state) \\(.title) \\(.html_url)"')


def is_noise(path, home):
    if NOISE_DIRS.intersection(path.split("/")[:-1]):
        return True
    cache = home.rstrip("/") + "/.cache"
    return path == cache or path.startswith(cache + "/")


def worktree_twin(path):
    """Return the main-checkout path for <root>/.worktrees/<name>/rel, else None."""
    root, sep, rest = path.partition("/.worktrees/")
    parts = rest.split("/", 1)
    return f"{root}/{parts[1]}" if sep and len(parts) == 2 else None


def drop_worktree_dupes(paths, cwd):
    present = set(paths)
    keep = []
    for p in paths:
        twin = worktree_twin(p)
        inside = p.rsplit("/.worktrees/", 1)[0] + "/.worktrees/" + \
            p.split("/.worktrees/", 1)[1].split("/", 1)[0] if twin else ""
        if twin in present and not (cwd + "/").startswith(inside + "/"):
            continue
        keep.append(p)
    return keep


def repo_root(cwd):
    d = cwd
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def under(path, d):
    return path.startswith(d.rstrip("/") + "/")


def nearness(path, cwd, root, home):
    if under(path, cwd):
        return 0
    if root and under(path, root):
        return 1
    if root and under(path, os.path.dirname(root)):
        return 2
    return 3 if under(path, home) else 4


def name_score(path, term):
    return 1.0 if term.lower() in os.path.basename(path).lower() else 0.6


def rank_disk(paths, term, limit, cwd, home):
    paths = drop_worktree_dupes([p for p in paths if not is_noise(p, home)], cwd)
    root = repo_root(cwd)
    paths.sort(key=lambda p: (-name_score(p, term), nearness(p, cwd, root, home), p))
    return paths[:limit]


ZONE_BUDGET = 3  # seconds for each live zone (1 and 2)
HOT_DEPTH = "2"
HOT_FOLDERS = ("Downloads", "Desktop", "Documents")
LOCATE_DB = "/var/lib/plocate/plocate.db"


FIND_DEPTH = "6"  # coreutils find is always bounded: depth here, time by the zone budget


def fd_cmd(terms, scopes, all_files=False, full_path=True, depth=None):
    excl = [x for n in sorted(NOISE_DIRS) for x in ("-E", n)]
    return ["fd", "-H", *(["-I"] if all_files else []), "-i", *(["-p"] if full_path else []), *excl,
            *(["--max-depth", depth] if depth else []), "--", terms[0], *scopes]


def find_cmd(terms, start):
    """Coreutils find from one scoped START, bounded by depth, noise folders pruned."""
    prune = [x for i, n in enumerate(sorted(NOISE_DIRS)) for x in (["-o"] if i else []) + ["-name", n]]
    return ["find", start, "-maxdepth", FIND_DEPTH, "-type", "d", "(", *prune, ")", "-prune",
            "-o", "-ipath", f"*{terms[0]}*", "-print"]


def names_cmd(a, zone, scope, notes, first="fd"):
    """Pick the live names tool for one zone: [git ls-files ->] fd -> find. None to skip."""
    t = a.terms
    chain = ["fd", "find"]
    if first == "git":
        chain.insert(0, "git")
    have = [c for c in chain if shutil.which(c)]
    if not have:
        return chain[0], None  # run_one reports the missing tool
    tool = have[0]
    if tool != chain[0]:
        label = {"git": "git ls-files"}
        notes.append(f"zone {zone}: {label.get(chain[0], chain[0])} missing, using {tool}")
    if tool == "git":
        flags = [] if a.all else ["--exclude-standard"]
        return tool, ["git", "ls-files", "-co", *flags]
    if tool == "fd":
        return tool, fd_cmd(t, [scope], a.all)
    return tool, find_cmd(t, scope)


def content_cmd(a, notes):
    """Contents in a repo: git grep -> rg -> grep -r, inside the current git repo only."""
    t = a.terms
    chain = ["git grep", "rg", "grep -r"]
    cmds = {
        "git grep": ["git", "grep", "-n", "-I", "-i", "--all-match",
                     *(["--untracked", "--no-exclude-standard"] if a.all else []),
                     *[x for w in t for x in ("-e", w)]],
        "rg": ["rg", "-n", "-i", "--no-heading", *(["-u"] if a.all else []), "-e", t[0]],
        "grep -r": ["grep", "-r", "-n", "-I", "-i", "-e", t[0], "."],
    }
    have = [c for c in chain if shutil.which(c.split()[0])]
    if not have:
        return cmds[chain[0]]
    if have[0] != chain[0]:
        gone = chain[:chain.index(have[0])]
        notes.append(f"zone content: {', '.join(gone)} missing, using {have[0]}")
    return cmds[have[0]]


def disk_jobs(a, cwd, home, notes):
    """Return (label, cmd, run-dir, budget) per zone; labels are disk:<zone>."""
    t = a.terms
    plocate = ["plocate", "-i", "-l", str(DISK_FETCH), "--", *t]
    if a.under:
        _, cmd = names_cmd(a, 0, a.under, notes)
        return [("disk:0", cmd or fd_cmd(t, [a.under], a.all), None, a.timeout)]
    root = repo_root(cwd)
    base = root or cwd
    jobs = []
    if root:
        _, cmd = names_cmd(a, 0, ".", notes, first="git")
        jobs.append(("disk:0", cmd or ["git", "ls-files"], root, a.timeout))
        jobs.append(("disk:content", content_cmd(a, notes), root, a.timeout))
    else:
        _, cmd = names_cmd(a, 0, ".", notes)
        jobs.append(("disk:0", cmd or fd_cmd(t, ["."], a.all), cwd, a.timeout))
    budget = min(a.timeout, ZONE_BUDGET)
    live = shutil.which("fd") is not None
    parent = os.path.dirname(base)
    hot = [os.path.join(home, d) for d in HOT_FOLDERS] + ["/tmp"]
    hot = [d for d in hot if os.path.isdir(d)]
    if live:
        if parent != base:
            jobs.append(("disk:1", fd_cmd(t, [parent], a.all), None, budget))
        if hot:
            jobs.append(("disk:2", fd_cmd(t, hot, a.all, full_path=False, depth=HOT_DEPTH),
                         None, budget))
    else:
        notes.append("zone 1, zone 2: fd missing, find is not used outside the current "
                     "folder (no walk of the home folder), plocate covers them")
    jobs.append(("disk:3", plocate, None, a.timeout))
    jobs.append(("disk:hint", ["plocate", "-i", "-A", "-l", str(DISK_FETCH), "--", base, *t],
                 None, a.timeout))
    return jobs


def locate_db_date():
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(os.stat(LOCATE_DB).st_mtime))
    except OSError:
        return "date unknown"


def broad_hint(fetched, kept, noise):
    """Zone 3 hit its cap, or most of its hits were pruned: tell the user how to narrow."""
    if not fetched:
        return []
    capped = fetched >= DISK_FETCH
    pruned = fetched >= 10 and noise / fetched > 0.8
    if not (capped or pruned):
        return []
    top = Counter(os.path.dirname(p) for p in kept).most_common(3)
    folders = ", ".join(f"{d} ({n})" for d, n in top) or "none"
    return [f"disk: the term is broad ({fetched} zone 3 hits, {len(kept)} kept). Next steps: "
            "add a path fragment or an extension, use a string from the content, "
            f"use --under DIR. Folders with most hits: {folders}"]


def merge_disk(results, a, cwd, home, must):
    """Combine the per-zone results into ranked [disk] lines and stderr notes."""
    root = repo_root(cwd)
    base = root or cwd
    low_terms = [w.lower() for w in a.terms]
    entries, notes, seen = [], [], {}
    zone0_count, hint_count, used3 = 0, 0, False
    z3_fetched, z3_kept, z3_noise = 0, [], 0
    for label, lines, err in results:
        zone = label.split(":", 1)[1]
        if err and not err.endswith("no hits"):
            notes.append(err)
        if zone == "3":
            used3 = used3 or not (err or "").endswith("not on PATH")
        if zone == "hint":
            hint_count = len(lines)
            continue
        if zone == "content":
            entries += [(0, 1, ln, ln) for ln in lines[:a.limit]]
            continue
        rel = root if zone == "0" and root else cwd
        if zone == "3":
            z3_fetched = len(lines)
        for ln in lines:
            low = ln.lower()
            if zone == "0" and not all(w in low for w in low_terms):
                continue
            if zone in ("1", "2") and not all(w in low for w in low_terms[1:]):
                continue
            if not all(m.lower() in low for m in must):
                continue
            absp = os.path.normpath(os.path.join(rel, ln))
            if is_noise(absp, home):
                z3_noise += zone == "3"
                continue
            if absp in seen:
                continue
            seen[absp] = ln
            if zone == "0":
                zone0_count += 1
            if zone == "3":
                z3_kept.append(absp)
            entries.append((int(zone) if zone != "3" else 3, 0, ln, absp))
    files = [e for e in entries if e[1] == 0]
    keep = set(drop_worktree_dupes([e[3] for e in files], cwd))
    files = [e for e in files if e[3] in keep]
    nr = repo_root(cwd)
    files.sort(key=lambda e: (e[0], -name_score(e[3], a.terms[0]),
                              nearness(e[3], cwd, nr, home), e[3]))
    content = [e for e in entries if e[1] == 1]
    out = [e[2] for e in files + content][:a.limit]
    if used3:
        notes.append(f"disk: zone 3 uses plocate, the locate database may be stale "
                     f"(locate database: {locate_db_date()})")
    notes += broad_hint(z3_fetched, z3_kept, z3_noise)
    if not a.under and hint_count > zone0_count and zone0_count:
        notes.append("disk: plocate finds more hits than the live tool in this folder; "
                     "ignored files may be hidden, rerun with --all (fd -I)")
    if not out:
        notes.append("disk: no hits")
    return out, notes


def github_cmds(a):
    q = f'org:{a.org} ' + " ".join(f'"{t}"' for t in a.terms)
    return [("github", ["gh", "api", "-X", "GET", "search/issues",
                        "-f", f"q={q}", "-f", f"per_page={a.limit}", "--jq", GH_JQ])]


def jira_cmds(a):
    jql = " AND ".join('text ~ "{}"'.format(t.replace("\\", "\\\\"))  # JQL string escape
                       for t in a.terms)
    return [(f"jira:{p}", ["jira", "issue", "list", "-p", p, "-q", jql,
                           "--order-by", "updated", "--plain", "--no-headers",
                           "--columns", "key,status,summary",
                           "--paginate", f"0:{a.limit}"])
            for p in a.jira_projects.split(",") if p]


JIRA_KEY = re.compile(r"[A-Z][A-Z0-9]+-[0-9]+")
GH_REF = re.compile(r"(?:([\w.-]+/[\w.-]+))?#([0-9]+)")


def id_route(term):
    """Return (label, command) when the term is an issue id, else None."""
    if JIRA_KEY.fullmatch(term):
        return "jira", ["jira", "issue", "view", term, "--plain"]
    m = GH_REF.fullmatch(term)
    if m:
        cmd = ["gh", "issue", "view", m.group(2)]
        return "github", cmd + (["-R", m.group(1)] if m.group(1) else [])
    return None


BUILDERS = {"disk": None, "github": github_cmds, "jira": jira_cmds}


def run_one(label, cmd, timeout, cwd=None):
    if shutil.which(cmd[0]) is None:
        return label, [], f"{label}: skipped, {cmd[0]} not on PATH"
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        if label in ("disk:1", "disk:2"):
            return label, [], (f"disk: zone {label[-1]} timed out after {timeout}s, "
                               "results may be incomplete")
        return label, [], f"{label}: timed out after {timeout}s"
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    if r.returncode == 1 and not lines and not r.stderr.strip():
        return label, [], f"{label}: no hits"  # locate and grep convention
    if r.returncode == 1 and not lines and "No result found" in r.stderr:
        return label, [], f"{label}: no hits"  # jira-cli: empty result, or unknown project
    if r.returncode != 0:
        text = r.stderr if r.stderr.strip() else r.stdout
        err = [ln.strip() for ln in text.splitlines() if ln.strip()][:1]
        return label, [], f"{label}: exit {r.returncode} {' '.join(err)}"
    return label, lines, None if lines else f"{label}: no hits"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("terms", nargs="+", metavar="TERM",
                    help="all must match; +TERM is mandatory")
    ap.add_argument("--sources", default=",".join(SOURCES))
    ap.add_argument("--org", default=os.environ.get(ORG_ENV, ""),
                    help=f"GitHub org for issue search (default: ${ORG_ENV})")
    ap.add_argument("--jira-projects", default=os.environ.get(JIRA_ENV, ""),
                    help=f"Jira project keys, comma separated (default: ${JIRA_ENV})")
    ap.add_argument("--limit", type=int, default=20,
                    help=f"hits per source, capped at {MAX_LIMIT}")
    ap.add_argument("--under", metavar="DIR",
                    help="search only DIR (one scoped zone, live tool)")
    ap.add_argument("--all", action="store_true",
                    help="turn off ignore rules (fd -I, git without --exclude-standard)")
    ap.add_argument("--timeout", type=int, default=30,
                    help="seconds per source command; sources run in parallel")
    a = ap.parse_args(argv)
    must = [t[1:] for t in a.terms if t.startswith("+")]
    a.terms = [t[1:] if t.startswith("+") else t for t in a.terms]
    if any(not t.strip() for t in a.terms):
        ap.error("the term must not be empty")
    if any('"' in t for t in a.terms):
        ap.error('the term must not contain a double quote ("); '
                 "GitHub and Jira queries quote the term already")
    if a.limit < 1:
        ap.error("--limit must be at least 1")
    a.limit = min(a.limit, MAX_LIMIT)

    wanted = [s for s in a.sources.split(",") if s]
    bad = [s for s in wanted if s not in BUILDERS]
    if bad:
        ap.error(f"unknown source(s): {', '.join(bad)}; choose from {', '.join(SOURCES)}")

    if not wanted:
        ap.error("--sources is empty; choose from " + ", ".join(SOURCES))
    skipped = []
    if "github" in wanted and not a.org.strip():
        wanted.remove("github")
        skipped.append(f"github: skipped, no org; give --org or set {ORG_ENV}")
    if "jira" in wanted and not [p for p in a.jira_projects.split(",") if p]:
        wanted.remove("jira")
        skipped.append(f"jira: skipped, no projects; give --jira-projects or set {JIRA_ENV}")
    if not wanted:
        ap.error("nothing to search: " + "; ".join(skipped))

    fallback_notes = []
    route = id_route(a.terms[0]) if len(a.terms) == 1 and not must else None
    if route:
        jobs = [route]
    else:
        home = os.environ.get("HOME", "")
        cwd = os.getcwd()
        jobs = [job for s in wanted if s != "disk" for job in BUILDERS[s](a)]
        if "disk" in wanted:
            jobs = disk_jobs(a, cwd, home, fallback_notes) + jobs

    def go(j):
        if len(j) == 4:
            return run_one(j[0], j[1], j[3], j[2])
        return run_one(j[0], j[1], a.timeout)

    with ThreadPoolExecutor(max_workers=len(jobs) or 1) as pool:
        results = list(pool.map(go, jobs))

    for n in skipped + fallback_notes:
        print(n, file=sys.stderr)
    home = os.environ.get("HOME", "")
    disk = [r for r in results if r[0].startswith("disk:")]
    if disk:
        lines, notes = merge_disk(disk, a, os.getcwd(), home, must)
        for ln in lines:
            print(f"[disk] {ln}")
        for n in notes:
            print(n, file=sys.stderr)
    for label, lines, err in results:
        if label.startswith("disk:"):
            continue
        for ln in lines:
            print(f"[{label}] {ln}")
        if err:
            print(err, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
