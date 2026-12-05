"""overlap: other unmerged work touching the same files, reported early."""


def test_reports_other_worktrees_and_branches_on_shared_files(repo, run):
    mine = repo.worktree("feat/mine")
    repo.commit("src/a.py", "1\n", "feat: a", cwd=mine)
    repo.commit("src/b.py", "1\n", "feat: b", cwd=mine)
    theirs = repo.worktree("feat/theirs")
    repo.commit("src/a.py", "2\n", "feat: a too", cwd=theirs)
    unrelated = repo.worktree("feat/unrelated")
    repo.commit("docs/x.md", "x\n", "docs: x", cwd=unrelated)
    r = run(mine, "overlap", "--no-gh")
    assert sorted(r["files"]) == ["src/a.py", "src/b.py"]
    hits = {o["branch"]: o for o in r["overlaps"]}
    assert set(hits) == {"feat/theirs"}
    assert hits["feat/theirs"]["shared"] == ["src/a.py"]
    assert hits["feat/theirs"]["worktree"].endswith("wt-feat-theirs")


def test_no_overlap_is_an_empty_list(repo, run):
    mine = repo.worktree("feat/solo")
    repo.commit("s.txt", "s\n", "feat: s", cwd=mine)
    assert run(mine, "overlap", "--no-gh")["overlaps"] == []


def test_shared_unpushed_ancestry_is_not_overlap(repo, run):
    """Branches cut from a local main that is ahead of origin share those commits; that is not parallel work."""
    repo.commit("base.txt", "unpushed\n", "feat: local only")
    mine = repo.worktree("feat/m")
    repo.commit("m.txt", "m\n", "feat: m", cwd=mine)
    other = repo.worktree("feat/o")
    repo.commit("o.txt", "o\n", "feat: o", cwd=other)
    r = run(mine, "overlap", "--no-gh")
    assert r["overlaps"] == []


def test_a_branch_already_inside_mine_is_not_overlap(repo, run):
    mine = repo.worktree("feat/top")
    repo.commit("t.txt", "1\n", "feat: t", cwd=mine)
    from conftest import git
    git(mine, "branch", "feat/older", "HEAD")
    repo.commit("t.txt", "2\n", "feat: t2", cwd=mine)
    assert run(mine, "overlap", "--no-gh")["overlaps"] == []
