"""Behaviour tests for takos_docs. `gh` is always a fake; no network."""

import json
import subprocess

import pytest
import takos_docs as td

GOV = "oneTakeda/takos-governance"


def make_repo(parent, name, remote, files):
    root = parent / name
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "remote", "add", "origin", remote], check=True)
    return root


class FakeGh:
    """Records calls; answers by (first-arg-prefix) from a dict of callables/values."""

    def __init__(self, tree=None, truncated=False, contents=None, search=None, fail=False):
        self.tree, self.truncated, self.contents = tree or [], truncated, contents or {}
        self.search, self.fail, self.calls = search or [], fail, []

    def __call__(self, args):
        self.calls.append(args)
        if self.fail:
            raise td.GhError("gh not authenticated")
        a = args[0]
        if "/git/trees/" in a:
            return json.dumps({"truncated": self.truncated, "tree": [{"path": p, "type": "blob"} for p in self.tree]})
        if a.startswith("search/code"):
            return json.dumps({"items": [{"path": p} for p in self.search]})
        if "/contents/" in a:
            path = a.split("/contents/", 1)[1].split("?")[0]
            v = self.contents[path]
            if isinstance(v, list):  # directory listing
                return json.dumps([{"path": f"{path}/{n}", "type": t} for n, t in v])
            return v
        raise AssertionError(a)


# ---- local discovery -------------------------------------------------------


def test_finds_local_repo_in_differently_cased_parent(tmp_path):
    parent = tmp_path / "ONETAKEDA"
    parent.mkdir()
    make_repo(parent, "weird-clone-name", f"https://github.com/{GOV}.git", {"controlled-docs/README.md": "x"})
    src = td.find_local(td.GOVERNANCE, home=tmp_path, env={})
    assert src is not None and src.root == parent / "weird-clone-name" / "controlled-docs"


def test_ignores_lookalike_dir_with_wrong_remote(tmp_path):
    parent = tmp_path / "oneTakeda"
    parent.mkdir()
    (parent / "controlled-docs").mkdir()  # stray, not a git repo
    make_repo(parent, "other", "https://github.com/oneTakeda/other.git", {"controlled-docs/a.md": "x"})
    assert td.find_local(td.GOVERNANCE, home=tmp_path, env={}) is None


def test_env_override_wins(tmp_path):
    r = make_repo(tmp_path, "elsewhere", f"git@github.com:{GOV}.git", {"controlled-docs/a.md": "x"})
    src = td.find_local(td.GOVERNANCE, home=tmp_path / "nohome", env={"TAKOS_GOVERNANCE_DIR": str(r)})
    assert src.root == r / "controlled-docs"


def test_agent_skills_target_is_worktree_with_docs_and_skills(tmp_path):
    parent = tmp_path / "shalomb" / "agent-skills"
    wt = make_repo(
        parent / ".worktrees",
        "main",
        "https://github.com/shalomb/agent-skills.git",
        {"docs/reference/specification.md": "s", "skills/a/SKILL.md": "k"},
    )
    src = td.find_local(td.AGENT_SKILLS, home=tmp_path, env={})
    assert src.root == wt


def test_prefers_canonically_named_clone_over_other_clones_of_same_remote(tmp_path):
    parent = tmp_path / "oneTakeda"
    parent.mkdir()
    for n in ("aaa-fork-clone", "takos-governance", "zzz"):
        make_repo(parent, n, f"https://github.com/{GOV}.git", {"controlled-docs/a.md": "x"})
    assert td.find_local(td.GOVERNANCE, home=tmp_path, env={}).root.parent.name == "takos-governance"


def test_prefers_main_worktree_over_snapshot_worktrees(tmp_path):
    wts = tmp_path / "shalomb" / "agent-skills" / ".worktrees"
    for n in ("chore-snapshot", "main"):
        make_repo(wts, n, "https://github.com/shalomb/agent-skills.git", {"docs/a.md": "x", "skills/b.md": "x"})
    assert td.find_local(td.AGENT_SKILLS, home=tmp_path, env={}).root.name == "main"


# ---- local source ----------------------------------------------------------


@pytest.fixture
def local(tmp_path):
    root = tmp_path / "controlled-docs"
    (root / "sops").mkdir(parents=True)
    (root / "sops" / "SOP-0000380-incident-management.md").write_text(
        '---\ntitle: "ITSM - Incident Management"\n---\nbody about P1 escalation'
    )
    (root / "sops" / "images").mkdir()
    (root / "sops" / "images" / "x.png").write_bytes(b"\x89PNG")
    (root / "cloud").mkdir()
    (root / "cloud" / "aws-tagging-standard.md").write_text("---\ntitle: Tagging\n---\ntags")
    return td.LocalSource(root)


def test_local_list_only_markdown_sorted(local):
    assert local.list() == ["cloud/aws-tagging-standard.md", "sops/SOP-0000380-incident-management.md"]


def test_local_search_matches_path_title_and_body(local):
    assert [h.path for h in td.search(local, "incident")] == ["sops/SOP-0000380-incident-management.md"]
    assert [h.path for h in td.search(local, "ITSM")] == ["sops/SOP-0000380-incident-management.md"]
    assert [h.path for h in td.search(local, "escalation")] == ["sops/SOP-0000380-incident-management.md"]
    assert td.search(local, "nomatch") == []


def test_local_read_rejects_path_escape(local):
    with pytest.raises(ValueError):
        local.read("../../etc/passwd")


# ---- gh source -------------------------------------------------------------

TREE = [
    "README.md",
    "controlled-docs/README.md",
    "controlled-docs/sops/SOP-0000380-incident-management.md",
    "controlled-docs/sops/images/SOP-1/a.png",
    "controlled-docs/cloud/aws-tagging-standard.md",
]


def test_gh_list_uses_one_tree_call_and_strips_prefix():
    gh = FakeGh(tree=TREE)
    src = td.GhSource(GOV, "controlled-docs", gh=gh)
    assert src.list() == ["README.md", "cloud/aws-tagging-standard.md", "sops/SOP-0000380-incident-management.md"]
    assert len(gh.calls) == 1 and "git/trees/HEAD?recursive=1" in gh.calls[0][0]


def test_gh_list_picks_up_new_files_without_any_map():
    gh = FakeGh(tree=TREE + ["controlled-docs/security/new-policy.md"])
    assert "security/new-policy.md" in td.GhSource(GOV, "controlled-docs", gh=gh).list()


def test_gh_truncated_tree_falls_back_to_directory_walk():
    gh = FakeGh(
        truncated=True,
        tree=["controlled-docs/ignored.md"],
        contents={
            "controlled-docs": [("README.md", "file"), ("sops", "dir")],
            "controlled-docs/sops": [("a.md", "file"), ("images", "dir")],
            "controlled-docs/sops/images": [("x.png", "file")],
        },
    )
    assert td.GhSource(GOV, "controlled-docs", gh=gh).list() == ["README.md", "sops/a.md"]


def test_gh_read_fetches_raw_contents():
    gh = FakeGh(contents={"controlled-docs/sops/a.md": "RAW"})
    assert td.GhSource(GOV, "controlled-docs", gh=gh).read("sops/a.md") == "RAW"
    assert "application/vnd.github.raw" in " ".join(gh.calls[0])


def test_gh_search_combines_path_match_and_code_search():
    src = td.GhSource(GOV, "controlled-docs", gh=FakeGh(tree=TREE, search=[]))
    assert [h.path for h in td.search(src, "incident")] == ["sops/SOP-0000380-incident-management.md"]
    body_only = FakeGh(tree=TREE, search=["controlled-docs/cloud/aws-tagging-standard.md", "elsewhere/x.md"])
    hits = td.search(td.GhSource(GOV, "controlled-docs", gh=body_only), "owner")  # body-only term
    assert [h.path for h in hits] == ["cloud/aws-tagging-standard.md"]


def test_gh_search_survives_code_search_failure():
    class Flaky(FakeGh):
        def __call__(self, args):
            if args[0].startswith("search/code"):
                raise td.GhError("rate limited")
            return super().__call__(args)

    hits = td.search(td.GhSource(GOV, "controlled-docs", gh=Flaky(tree=TREE)), "tagging")
    assert [h.path for h in hits] == ["cloud/aws-tagging-standard.md"]


# ---- resolve ---------------------------------------------------------------


def test_resolve_prefers_local(tmp_path):
    make_repo(tmp_path / "oneTakeda", "g", f"https://github.com/{GOV}", {"controlled-docs/a.md": "x"})
    gh = FakeGh()
    src = td.resolve(td.GOVERNANCE, home=tmp_path, env={}, gh=gh)
    assert isinstance(src, td.LocalSource) and gh.calls == []


def test_resolve_falls_back_to_gh(tmp_path):
    src = td.resolve(td.GOVERNANCE, home=tmp_path, env={}, gh=FakeGh(tree=TREE))
    assert isinstance(src, td.GhSource)


def test_resolve_without_local_or_gh_gives_mcp_hint(tmp_path):
    with pytest.raises(td.NoSource) as e:
        td.resolve(td.GOVERNANCE, home=tmp_path, env={}, gh=FakeGh(fail=True))
    assert "get_file_contents" in str(e.value) and GOV in str(e.value)


# ---- CLI -------------------------------------------------------------------


def test_cli_list_json_reports_mode(tmp_path, capsys):
    make_repo(tmp_path / "oneTakeda", "g", f"https://github.com/{GOV}", {"controlled-docs/a.md": "x"})
    rc = td.main(["list"], home=tmp_path, env={}, gh=FakeGh())
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["mode"] == "local" and out["files"] == ["a.md"]


def test_cli_read_prints_content(tmp_path, capsys):
    make_repo(tmp_path / "oneTakeda", "g", f"https://github.com/{GOV}", {"controlled-docs/a.md": "hello"})
    assert td.main(["read", "a.md"], home=tmp_path, env={}, gh=FakeGh()) == 0
    assert capsys.readouterr().out == "hello"


def test_cli_authoring_target_selects_agent_skills(tmp_path, capsys):
    rc = td.main(
        ["--target", "authoring", "list"],
        home=tmp_path,
        env={},
        gh=FakeGh(tree=["docs/reference/specification.md", "skills/a/SKILL.md", "tools/x.py"]),
    )
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["mode"] == "gh" and out["files"] == ["docs/reference/specification.md", "skills/a/SKILL.md"]


def test_cli_no_source_exits_2_with_hint(tmp_path, capsys):
    rc = td.main(["list"], home=tmp_path, env={}, gh=FakeGh(fail=True))
    assert rc == 2 and "get_file_contents" in capsys.readouterr().err
