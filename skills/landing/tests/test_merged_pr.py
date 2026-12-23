"""A merged PR proves only the commits it contained: later commits are never deleted."""
from conftest import git


def pushed(repo, branch="feat/a"):
    wt = repo.worktree(branch)
    head = repo.commit("a.txt", "a\n", "feat: a", cwd=wt)
    git(wt, "push", "-q", "origin", branch)
    return wt, head


def merged(land, monkeypatch, oid, into="main"):
    """gh reports PR #7 for this branch as squash-merged into `into` at `oid`."""
    monkeypatch.setattr(land, "gh_json", lambda *a: [{"number": 7, "state": "MERGED", "headRefOid": oid,
                                                          "baseRefName": into}]
                        if a[:2] == ("pr", "list") else None)
    monkeypatch.setattr(land, "origin_host", lambda: "github")


def test_squash_merged_branch_is_cleaned(repo, run, land, monkeypatch):
    wt, head = pushed(repo)
    merged(land, monkeypatch, head)
    r = run(wt, "cleanup", "--apply")
    assert r["applied"] is True and all(d["ok"] for d in r["done"]) and not wt.exists()
    assert "feat/a" not in git(repo.path, "branch", "--list")
    assert "feat/a" not in git(repo.path, "ls-remote", "--heads", "origin")


def test_commits_after_the_merge_block_cleanup(repo, run, land, monkeypatch):
    wt, head = pushed(repo)
    later = repo.commit("b.txt", "b\n", "feat: later", cwd=wt)
    merged(land, monkeypatch, head)
    r = run(wt, "cleanup", "--apply")
    assert r["applied"] is False and any("after PR #7 was merged" in b for b in r["blocked"])
    assert git(repo.path, "rev-parse", "feat/a") == later


def test_local_branch_behind_the_merged_pr_is_landed(repo, run, land, monkeypatch):
    wt, _ = pushed(repo)
    tip = repo.commit("b.txt", "b\n", "feat: b", cwd=wt)
    git(wt, "push", "-q", "origin", "feat/a")
    git(wt, "reset", "-q", "--hard", "HEAD~1")
    merged(land, monkeypatch, tip)
    assert run(wt, "plan")["landed"] is True


def test_remote_branch_with_unlanded_commits_is_kept(repo, run, land, monkeypatch):
    wt, head = pushed(repo)
    repo.commit("b.txt", "b\n", "feat: pushed from elsewhere", cwd=wt)
    git(wt, "push", "-q", "origin", "feat/a")
    git(wt, "reset", "-q", "--hard", head)
    merged(land, monkeypatch, head)
    p = run(wt, "plan")
    assert p["landed"] is True
    assert "remote-branch" not in [a["kind"] for a in p["cleanup"]]
    assert any("origin/feat/a" in w for w in p["warnings"])


def test_pr_merged_into_another_branch_is_not_landed(repo, run, land, monkeypatch):
    wt, head = pushed(repo)
    merged(land, monkeypatch, head, into="feat/parent")
    p = run(wt, "plan")
    assert (p["landed"], p["status"], p["cleanup"]) == (False, "to land", [])
    r = run(wt, "cleanup", "--apply")
    assert r["applied"] is False and wt.exists()
    assert git(repo.path, "rev-parse", "feat/a") == head
