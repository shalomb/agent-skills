"""A bare repo with worktrees has no primary checkout: use the worktree of the default branch."""
import pytest
from conftest import git


@pytest.fixture
def bare(repo, tmp_path):
    root = tmp_path / "bare"
    git(tmp_path, "clone", "-q", "--bare", str(repo.origin), str(root))
    git(root, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
    for k, v in (("user.name", "T"), ("user.email", "t@x"), ("commit.gpgsign", "false"), ("core.hooksPath", "/dev/null")):
        git(root, "config", k, v)
    git(root, "fetch", "-q", "origin")
    git(root, "worktree", "add", "-q", "-b", "feat/a", str(root / "wt-a"), "main")
    return root


def test_main_checkout_is_the_default_branch_worktree(bare, run):
    git(bare, "worktree", "add", "-q", str(bare / "wt-main"), "main")
    assert run(bare / "wt-a", "plan", "--no-gh")["main_checkout"] == str(bare / "wt-main")


def test_default_branch_worktree_is_never_offered_for_removal(bare, run):
    git(bare, "worktree", "add", "-q", str(bare / "wt-main"), "main")
    assert run(bare / "wt-a", "plan", "main", "--no-gh")["cleanup"] == []


def test_without_a_default_worktree_there_is_none_and_cleanup_still_works(bare, repo, run):
    wt = bare / "wt-a"
    repo.commit("a.txt", "a\n", "feat: a", cwd=wt)
    git(wt, "push", "-q", "origin", "HEAD:main")
    assert run(wt, "plan", "--no-gh")["main_checkout"] is None
    r = run(wt, "cleanup", "--apply", "--no-gh")
    assert r["applied"] is True and not wt.exists()
