"""target: plan and cleanup act on a named worktree, branch or PR instead of HEAD."""
import json
import os
from pathlib import Path

import pytest
from conftest import git


def feature(repo, branch, land=False):
    wt = repo.worktree(branch)
    repo.commit(f"{branch}.txt".replace("/", "-"), "x\n", f"feat: {branch}", cwd=wt)
    git(wt, "push", "-q", "origin", branch)
    if land:
        git(repo.path, "merge", "-q", "--ff-only", branch)
        git(repo.path, "push", "-q", "origin", "main")
    return wt


@pytest.fixture
def fake_gh(tmp_path, monkeypatch):
    """`gh` on PATH: answers `pr view` and `pr list` from one PR, `repo view` with me/repo."""

    def _install(**pr):
        pr = {"number": 7, "state": "OPEN", "headRefName": "feat/a", "baseRefName": "main", "isCrossRepository": False,
              "url": "https://github.com/me/repo/pull/7", **pr}
        d = tmp_path / "bin"
        d.mkdir()
        gh = d / "gh"
        gh.write_text(f"""#!/bin/sh
case "$1 $2" in
  "pr view") echo '{json.dumps(pr)}' ;;
  "pr list") echo '{json.dumps([pr])}' ;;
  "repo view") echo '{json.dumps({"visibility": "PRIVATE", "owner": {"login": "me"}, "nameWithOwner": "me/repo"})}' ;;
  *) exit 1 ;;
esac
""")
        gh.chmod(0o755)
        monkeypatch.setenv("PATH", f"{d}{os.pathsep}{os.environ['PATH']}")

    return _install


def test_worktree_name_plans_that_worktree(repo, run):
    wt = feature(repo, "feat/a")
    p = run(repo.path, "plan", "wt-feat-a", "--no-gh")
    assert p["target"]["kind"] == "worktree"
    assert (p["branch"], p["worktree"], p["ahead"]) == ("feat/a", str(wt), 1)


def test_branch_with_a_worktree_sees_that_worktrees_dirt(repo, run):
    wt = feature(repo, "feat/a")
    (wt / "scratch").write_text("wip")
    p = run(repo.path, "plan", "feat/a", "--no-gh")
    assert p["target"]["kind"] == "branch"
    assert p["worktree"] == str(wt) and p["dirty"] is True


def test_branch_without_a_worktree_ignores_the_callers_state(repo, run):
    wt = feature(repo, "feat/a")
    repo.commit("g.txt", "g\n", "fixup! feat: feat/a", cwd=wt)
    head = git(wt, "rev-parse", "HEAD")
    git(repo.path, "worktree", "remove", str(wt))
    (repo.path / "scratch").write_text("the caller's own mess")
    p = run(repo.path, "plan", "feat/a", "--no-gh")
    assert (p["branch"], p["head"], p["worktree"]) == ("feat/a", head, None)
    assert p["dirty"] is False and p["ahead"] == 2 and p["on_default"] is False
    assert [c["subject"] for c in p["fold"]] == ["fixup! feat: feat/a"]


def test_branch_only_on_origin_offers_no_local_deletion(repo, run):
    wt = feature(repo, "feat/a", land=True)
    git(repo.path, "worktree", "remove", str(wt))
    git(repo.path, "branch", "-D", "feat/a")
    p = run(repo.path, "plan", "feat/a", "--no-gh")
    assert p["landed"] is True
    kinds = [a["kind"] for a in p["cleanup"]]
    assert "remote-branch" in kinds and "branch" not in kinds and "worktree" not in kinds


def test_cleanup_deletes_the_target_and_not_the_callers_branch(repo, run):
    caller = feature(repo, "feat/caller")
    wt = feature(repo, "feat/a", land=False)
    git(repo.path, "merge", "-q", "--ff-only", "feat/a")
    git(repo.path, "push", "-q", "origin", "main")
    r = run(caller, "cleanup", "feat/a", "--apply", "--no-gh")
    assert r["applied"] is True and all(d["ok"] for d in r["done"])
    assert not wt.exists() and caller.exists()
    left = git(repo.path, "branch", "--list")
    assert "feat/a" not in left and "feat/caller" in left


def test_cleanup_refuses_a_target_that_has_not_landed(repo, run):
    wt = feature(repo, "feat/a")
    r = run(repo.path, "cleanup", "feat/a", "--apply", "--no-gh")
    assert r["applied"] is False and wt.exists()
    assert any("not landed" in b for b in r["blocked"])


def test_name_of_a_worktree_and_a_different_branch_is_refused(repo, run):
    wt = feature(repo, "feat/a", land=True)
    git(repo.path, "branch", "wt-feat-a")
    r = run(repo.path, "cleanup", "wt-feat-a", "--apply", "--no-gh")
    assert "ambiguous" in r["error"] and Path(wt).exists()


def test_unknown_name_is_an_error(repo, run):
    assert "nope" in run(repo.path, "plan", "nope", "--no-gh")["error"]


@pytest.mark.parametrize("name", ["7", "#7", "https://github.com/me/repo/pull/7"])
def test_pr_number_and_url_resolve_to_the_head_branch(repo, run, fake_gh, name):
    wt = feature(repo, "feat/a")
    fake_gh()
    p = run(repo.path, "plan", name)
    assert p["target"]["pr"] == 7
    assert (p["branch"], p["worktree"]) == ("feat/a", str(wt))


def test_branch_named_like_a_number_wins_over_the_pr(repo, run, fake_gh):
    feature(repo, "7")
    fake_gh()
    assert run(repo.path, "plan", "7", "--no-gh")["branch"] == "7"


def test_pr_url_from_another_repo_is_refused(repo, run, fake_gh):
    feature(repo, "feat/a")
    fake_gh(url="https://github.com/them/other/pull/7")
    r = run(repo.path, "plan", "https://github.com/them/other/pull/7")
    assert "them/other" in r["error"]


def test_fork_pr_is_refused_even_when_a_local_branch_has_the_same_name(repo, run, fake_gh):
    wt = feature(repo, "feat/a", land=True)
    fake_gh(isCrossRepository=True)
    r = run(repo.path, "cleanup", "7", "--apply")
    assert "fork" in r["error"] and wt.exists()


def test_pr_target_needs_gh(repo, run):
    assert "gh" in run(repo.path, "plan", "#7", "--no-gh")["error"]


def test_merged_pr_whose_branch_is_gone_has_nothing_left_to_clean(repo, run, fake_gh):
    fake_gh(state="MERGED")
    p = run(repo.path, "plan", "#7")
    assert p["landed"] is True and p["cleanup"] == [] and p["head"] is None


def test_pr_merged_into_another_branch_has_not_landed(repo, run, fake_gh):
    fake_gh(state="MERGED", baseRefName="feat/parent")
    p = run(repo.path, "plan", "#7")
    assert p["landed"] is False and p["cleanup"] == []
