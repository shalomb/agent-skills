"""cleanup: dry-run by default; --apply runs from the main checkout and touches only this work."""
from pathlib import Path

from conftest import git


def landed(repo, branch):
    wt = repo.worktree(branch)
    repo.commit(f"{branch}.txt".replace("/", "-"), "x\n", "feat: x", cwd=wt)
    git(wt, "push", "-q", "origin", branch)
    git(repo.path, "merge", "-q", "--ff-only", branch)
    git(repo.path, "push", "-q", "origin", "main")
    return wt


def test_dry_run_changes_nothing(repo, run):
    wt = landed(repo, "feat/a")
    r = run(wt, "cleanup")
    assert r["applied"] is False and Path(wt).exists()


def test_apply_removes_worktree_local_and_remote_branch(repo, run):
    wt = landed(repo, "feat/a")
    r = run(wt, "cleanup", "--apply", "--no-gh")
    assert r["applied"] is True and not Path(wt).exists()
    assert "feat/a" not in git(repo.path, "branch", "--list")
    assert "feat/a" not in git(repo.path, "ls-remote", "--heads", "origin")


def test_other_work_is_untouched(repo, run):
    other = repo.worktree("feat/other")
    repo.commit("o.txt", "o\n", "feat: o", cwd=other)
    wt = landed(repo, "feat/a")
    run(wt, "cleanup", "--apply", "--no-gh")
    assert Path(other).exists() and "feat/other" in git(repo.path, "branch", "--list")


def test_refuses_when_not_landed(repo, run):
    wt = repo.worktree("feat/b")
    repo.commit("b.txt", "b\n", "feat: b", cwd=wt)
    r = run(wt, "cleanup", "--apply", "--no-gh")
    assert r["applied"] is False and Path(wt).exists()
    assert any("not landed" in b for b in r["blocked"])


def test_squash_merged_pr_allows_force_delete(land):
    acts = land.cleanup_actions(branch="feat/s", worktree="/w", main_checkout="/m", ancestor=False,
                                pr_merged=True, dirty=False, remote_branch=False, landed=True)
    assert ["git", "branch", "-D", "feat/s"] in [a["cmd"] for a in acts]
    acts = land.cleanup_actions(branch="feat/s", worktree="/w", main_checkout="/m", ancestor=False,
                                pr_merged=False, dirty=False, remote_branch=False, landed=True)
    assert not [a for a in acts if a["kind"] == "branch"]
