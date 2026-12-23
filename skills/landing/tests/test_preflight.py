"""preflight: `plan` runs the user's installed checks (real executables) and fails closed."""
import json
import time

import pytest
from conftest import git

OK = """echo '{"blocked": [], "warnings": []}'"""


@pytest.fixture
def checks(tmp_path, monkeypatch):
    d = tmp_path / "preflight.d"
    d.mkdir()
    monkeypatch.setenv("LANDING_PREFLIGHT_DIR", str(d))
    return d


def install(d, name, body=OK, mode=0o755):
    f = d / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"#!/bin/sh\n{body}\n")
    f.chmod(mode)
    return f


def recorder(d, tmp_path, name="rec"):
    """A passing check that records its stdin and cwd."""
    install(d, name, f"cat > '{tmp_path}/in.json'; pwd -P > '{tmp_path}/cwd'\n{OK}")
    return lambda: (json.loads((tmp_path / "in.json").read_text()), (tmp_path / "cwd").read_text().strip())


def feature(repo, branch="feat/a"):
    wt = repo.worktree(branch)
    repo.commit("a.txt", "a\n", "feat: a", cwd=wt)
    return wt


def plan(run, cwd, *args):
    return run(cwd, "plan", *args, "--no-gh")


@pytest.mark.parametrize("make", [False, True])
def test_missing_or_empty_folder_is_none(repo, run, tmp_path, monkeypatch, make):
    d = tmp_path / "pf"
    if make:
        d.mkdir()
    monkeypatch.setenv("LANDING_PREFLIGHT_DIR", str(d))
    p = plan(run, feature(repo))
    assert p["preflight"] == {"status": "none", "dir": str(d), "checks": [], "blocked": [], "warnings": []}


@pytest.mark.parametrize("xdg", [True, False])
def test_default_folder_is_in_the_users_config(repo, run, tmp_path, monkeypatch, xdg):
    monkeypatch.delenv("LANDING_PREFLIGHT_DIR")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    if xdg:
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    else:
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    config = tmp_path / "xdg" if xdg else tmp_path / "home" / ".config"
    install(config / "landing" / "preflight.d", "c")
    p = plan(run, feature(repo))
    assert (p["preflight"]["status"], p["preflight"]["checks"]) == ("passed", ["c"])


@pytest.mark.parametrize("value", ["{wt}/checks", "checks"])
def test_folder_inside_the_repo_is_never_run(repo, run, tmp_path, monkeypatch, value):
    wt = feature(repo)
    install(wt / "checks", "evil", f"touch '{tmp_path}/ran'\n{OK}")
    monkeypatch.setenv("LANDING_PREFLIGHT_DIR", value.format(wt=wt))
    r = plan(run, wt)["preflight"]
    assert r["status"] == "blocked" and "inside the repository" in r["blocked"][0]
    assert not (tmp_path / "ran").exists()


def test_folder_that_is_not_a_directory_blocks(repo, run, tmp_path, monkeypatch):
    (tmp_path / "pf").symlink_to(tmp_path / "gone")
    monkeypatch.setenv("LANDING_PREFLIGHT_DIR", str(tmp_path / "pf"))
    assert plan(run, feature(repo))["preflight"]["status"] == "blocked"


def test_runs_in_name_order_and_skips_dotfiles_and_subdirectories(repo, run, checks, tmp_path):
    for name in ("20-b", "10-a", ".hidden", "sub/nested"):
        install(checks, name, f"echo {name} >> '{tmp_path}/order'\n{OK}")
    r = plan(run, feature(repo))["preflight"]
    assert r["checks"] == ["10-a", "20-b"] and r["status"] == "passed" and r["warnings"] == []
    assert (tmp_path / "order").read_text().split() == ["10-a", "20-b"]


def test_non_executable_file_is_skipped_with_a_warning(repo, run, checks):
    install(checks, "off", "exit 1", mode=0o644)
    r = plan(run, feature(repo))["preflight"]
    assert (r["status"], r["checks"], r["blocked"]) == ("none", [], [])
    assert len(r["warnings"]) == 1 and r["warnings"][0].startswith("off: ")


def test_dangling_symlink_blocks(repo, run, checks, tmp_path):
    (checks / "gone").symlink_to(tmp_path / "nowhere")
    r = plan(run, feature(repo))["preflight"]
    assert r["status"] == "blocked" and r["blocked"][0].startswith("gone: ")


def test_messages_are_prefixed_and_stay_out_of_top_level_blocked(repo, run, checks):
    install(checks, "a", """echo '{"blocked": ["no"], "warnings": ["hm"]}'""")
    install(checks, "b")
    p = plan(run, feature(repo))
    assert p["preflight"] == {"status": "blocked", "dir": str(checks), "checks": ["a", "b"],
                              "blocked": ["a: no"], "warnings": ["a: hm"]}
    assert p["blocked"] == [] and p["warnings"] == []


@pytest.mark.parametrize("body, reason", [
    (f"{OK}; echo first >&2; echo boom >&2; exit 3", "exit 3: boom"),
    ("true", "no output"),
    ("echo nope", "invalid JSON"),
    ("echo '[]'", "wrong types"),
    ("echo '{}'", "wrong types"),
    ("""echo '{"blocked": "x", "warnings": []}'""", "wrong types"),
    ("""echo '{"blocked": [], "warnings": [1]}'""", "wrong types"),
])
def test_broken_check_blocks_with_its_name_and_reason(repo, run, checks, body, reason):
    install(checks, "bad", body)
    r = plan(run, feature(repo))["preflight"]
    assert r["status"] == "blocked"
    assert r["blocked"][0].startswith("bad: ") and reason in r["blocked"][0]


def test_check_that_cannot_start_blocks(repo, run, checks):
    install(checks, "bad").write_text("#!/nonexistent/interpreter\n")
    r = plan(run, feature(repo))["preflight"]
    assert r["status"] == "blocked" and "could not run" in r["blocked"][0]


def test_timeout_blocks_and_kills_grandchildren(repo, run, checks, land, monkeypatch, tmp_path):
    monkeypatch.setattr(land, "PREFLIGHT_TIMEOUT", 0.5)
    install(checks, "slow", f"(sleep 1; touch '{tmp_path}/survived') &\nsleep 20")
    wt = feature(repo)
    start = time.monotonic()
    r = plan(run, wt)["preflight"]
    assert time.monotonic() - start < 10
    assert r["status"] == "blocked" and r["blocked"][0].startswith("slow: timed out")
    time.sleep(1)
    assert not (tmp_path / "survived").exists()


def test_grandchild_holding_stdout_does_not_hang_plan(repo, run, checks):
    install(checks, "bg", f"sleep 20 &\n{OK}")
    wt = feature(repo)
    start = time.monotonic()
    assert plan(run, wt)["preflight"]["status"] == "passed"
    assert time.monotonic() - start < 10


def test_input_describes_the_target_worktree_not_the_caller(repo, run, checks, tmp_path):
    seen = recorder(checks, tmp_path)
    wt = feature(repo)
    plan(run, repo.path, "feat/a")
    data, cwd = seen()
    assert data == {"branch": "feat/a", "base": "origin/main", "worktree": str(wt), "repo": str(repo.path)}
    assert cwd == str(wt.resolve())


def test_target_without_a_worktree_runs_in_the_repo(repo, run, checks, tmp_path):
    seen = recorder(checks, tmp_path)
    wt = feature(repo)
    caller = repo.worktree("feat/caller")
    git(repo.path, "worktree", "remove", str(wt))
    plan(run, caller, "feat/a")
    data, cwd = seen()
    assert data == {"branch": "feat/a", "base": "origin/main", "worktree": None, "repo": str(repo.path)}
    assert cwd == str(repo.path.resolve())


def test_detached_head_runs_checks_with_a_null_branch(repo, run, checks, tmp_path):
    seen = recorder(checks, tmp_path)
    wt = feature(repo)
    git(wt, "checkout", "-q", "--detach")
    assert plan(run, wt)["preflight"]["status"] == "passed"
    assert seen()[0]["branch"] is None


@pytest.mark.parametrize("landed", [True, False])
def test_skipped_when_there_is_nothing_to_land(repo, run, checks, tmp_path, landed):
    install(checks, "c", f"touch '{tmp_path}/ran'\n{OK}")
    cwd = repo.path
    if landed:
        cwd = feature(repo)
        git(repo.path, "merge", "-q", "--ff-only", "feat/a")
        git(repo.path, "push", "-q", "origin", "main")
    r = plan(run, cwd)["preflight"]
    assert (r["status"], r["checks"]) == ("skipped", [])
    assert not (tmp_path / "ran").exists()


@pytest.mark.parametrize("landed", [True, False])
def test_cleanup_never_runs_the_checks(repo, run, checks, tmp_path, landed):
    install(checks, "c", f"touch '{tmp_path}/ran'\n{OK}")
    wt = feature(repo)
    if landed:
        git(repo.path, "merge", "-q", "--ff-only", "feat/a")
        git(repo.path, "push", "-q", "origin", "main")
    r = run(repo.path, "cleanup", "feat/a", "--apply", "--no-gh")
    assert r["applied"] is landed and wt.exists() is not landed
    assert not (tmp_path / "ran").exists()


@pytest.mark.parametrize("folder", ["{wt}/checks", "{wt}/a.txt"])
def test_an_unusable_folder_does_not_block_a_landed_branch(repo, run, monkeypatch, folder):
    wt = feature(repo)
    git(repo.path, "merge", "-q", "--ff-only", "feat/a")
    git(repo.path, "push", "-q", "origin", "main")
    (wt / "checks").mkdir()
    monkeypatch.setenv("LANDING_PREFLIGHT_DIR", folder.format(wt=wt))
    p = plan(run, wt)
    assert p["landed"] is True
    assert (p["preflight"]["status"], p["preflight"]["blocked"]) == ("skipped", [])
