"""plan: where am I, what is this work, has it landed, what may be deleted."""
from conftest import git


def test_feature_worktree_not_landed(repo, run):
    wt = repo.worktree("feat/x")
    repo.commit("a.txt", "a\n", "feat: a", cwd=wt)
    p = run(wt, "plan", "--no-gh")
    assert p["branch"] == "feat/x"
    assert p["worktree"] == str(wt)
    assert p["main_checkout"] == str(repo.path)
    assert p["ahead"] == 1 and p["landed"] is False and p["dirty"] is False
    assert p["cleanup"] == []


def test_on_main_with_unpushed_commits(repo, run):
    repo.commit("b.txt", "b\n", "feat: b")
    p = run(repo.path, "plan", "--no-gh")
    assert p["on_default"] is True and p["ahead"] == 1 and p["landed"] is False
    assert p["cleanup"] == []


def test_landed_by_fast_forward_offers_safe_cleanup(repo, run):
    wt = repo.worktree("feat/y")
    repo.commit("c.txt", "c\n", "feat: c", cwd=wt)
    git(repo.path, "merge", "-q", "--ff-only", "feat/y")
    git(repo.path, "push", "-q", "origin", "main")
    p = run(wt, "plan", "--no-gh")
    assert p["landed"] is True
    kinds = [(a["kind"], a["target"]) for a in p["cleanup"]]
    assert ("worktree", str(wt)) in kinds and ("branch", "feat/y") in kinds
    assert all(a["cmd"][:3] != ["git", "branch", "-D"] for a in p["cleanup"])


def test_dirty_worktree_is_never_offered_for_removal(repo, run):
    wt = repo.worktree("feat/z")
    repo.commit("d.txt", "d\n", "feat: d", cwd=wt)
    git(repo.path, "merge", "-q", "--ff-only", "feat/z")
    git(repo.path, "push", "-q", "origin", "main")
    (wt / "scratch").write_text("wip")
    p = run(wt, "plan", "--no-gh")
    assert p["dirty"] is True
    assert not [a for a in p["cleanup"] if a["kind"] in ("worktree", "branch")]
    assert any("dirty" in b for b in p["blocked"])
