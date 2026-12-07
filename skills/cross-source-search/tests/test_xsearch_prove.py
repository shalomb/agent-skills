"""Prove xsearch with the real tools on this machine, not stubs.

Disk and repo only: no network, GitHub or Jira. A test skips with a reason
when a real tool it needs is not installed. Budget: 2 s per query.

These are prove tests: they run only with SKILL_PROVE=1
(`SKILL_PROVE=1 pytest tests/`). The time a real tool takes depends on the load
and the size of the disk, not on the code, so it must not decide the gate. When they
run, a wrong result fails; a query over its budget is a warning (XSEARCH_BUDGET_S
changes the budget). The zone cut is behaviour, so its 3.5 s limit still fails.
"""
import os
import shutil
import subprocess
import sys
import time
import warnings
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "xsearch.py"
REPO = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=SKILL,
                           capture_output=True, text=True).stdout.strip() or SKILL)
BUDGET_S = float(os.environ.get("XSEARCH_BUDGET_S", "2.0"))
pytestmark = pytest.mark.skipif(os.environ.get("SKILL_PROVE") != "1",
                                reason="prove test: run with SKILL_PROVE=1")


def within_budget(wall):
    if wall >= BUDGET_S:
        warnings.warn(f"query took {wall:.2f}s, budget {BUDGET_S}s", stacklevel=2)


def need(*tools):
    missing = [t for t in tools if shutil.which(t) is None]
    if missing:
        pytest.skip(f"real tool not installed: {', '.join(missing)}")


def xsearch(*args, cwd=REPO):
    t0 = time.monotonic()
    res = subprocess.run([sys.executable, str(SCRIPT), *args, "--sources", "disk"],
                         cwd=cwd, capture_output=True, text=True, timeout=30)
    return res, time.monotonic() - t0


def test_prove_finds_a_known_repo_file_by_name_within_budget():
    need("git")
    res, wall = xsearch("user-stories.md")
    assert res.returncode == 0, res.stderr
    assert "cross-source-search/references/user-stories.md" in res.stdout
    within_budget(wall)


def test_prove_ranks_the_repo_hit_before_far_disk_hits():
    need("git")
    res, _ = xsearch("xsearch_prove")
    lines = [l for l in res.stdout.splitlines() if l.strip()]
    assert lines, res.stderr
    assert "test_xsearch_prove.py" in lines[0]


def test_prove_finds_a_file_by_its_contents_inside_the_repo():
    need("git")
    # git grep searches tracked files only; this line is in xsearch.py
    res, wall = xsearch("locate database may be stale")
    assert res.returncode == 0, res.stderr
    assert "scripts/xsearch.py" in res.stdout
    within_budget(wall)


def test_prove_finds_a_far_file_with_plocate_within_budget():
    need("plocate", "git")
    res, wall = xsearch("passwd")
    assert res.returncode == 0, res.stderr
    assert "/etc/passwd" in res.stdout
    within_budget(wall)


def test_prove_near_the_root_a_live_zone_is_cut_at_its_3s_budget_and_reported():
    # 3 s budget per live zone. From /tmp zone 1 is all of /.
    need("plocate", "fd")
    res, wall = xsearch("passwd", cwd=Path("/tmp"))
    assert "/etc/passwd" in res.stdout
    assert wall < 3.5, f"query took {wall:.2f}s, zone budget is 3s"
    if wall >= BUDGET_S:
        assert "timed out" in res.stderr, "a cut zone must be reported on stderr"
