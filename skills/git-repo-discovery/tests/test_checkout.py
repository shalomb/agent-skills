"""Offline tests for scripts/checkout.sh using local bare git repositories."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_DIR / "scripts" / "checkout.sh"


def _git_env(base: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_AUTHOR_NAME": "Test User",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test User",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    if base:
        env.update(base)
    return env


def _git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
        env=_git_env(env),
    )


class OfflineRemoteEnv:
    """Manages local bare git repos mapped from https:// via git url.insteadOf."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.remotes = root / "remotes"
        self.cache = root / "cache"
        self.home = root / "home"
        self.remotes.mkdir()
        self.cache.mkdir()
        self.home.mkdir()

    def create_repo(self, host: str, org: str, repo: str, initial_text: str = "v1\n") -> Path:
        """Create a local bare repo at remotes/<host>/<org>/<repo>.git and return a seed clone."""
        bare = self.remotes / host / org / f"{repo}.git"
        bare.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "init", "--bare", "-b", "main", str(bare)],
            check=True,
            capture_output=True,
            text=True,
            env=_git_env(),
        )
        _git(bare, "config", "uploadpack.allowFilter", "true")

        seed = self.root / "seeds" / host / org / repo
        seed.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "clone", str(bare), str(seed)],
            check=True,
            capture_output=True,
            text=True,
            env=_git_env(),
        )
        (seed / "README.md").write_text(initial_text)
        _git(seed, "add", "README.md")
        _git(seed, "commit", "-m", "initial commit")
        _git(seed, "push", "-u", "origin", "main")
        return seed

    def push_update(self, seed: Path, filename: str, content: str, message: str) -> str:
        (seed / filename).write_text(content)
        _git(seed, "add", filename)
        _git(seed, "commit", "-m", message)
        _git(seed, "push", "origin", "main")
        return _git(seed, "rev-parse", "HEAD").stdout.strip()

    def run_checkout(
        self, *args: str, extra_env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        env = _git_env(
            {
                "HOME": str(self.home),
                "LIBRARIAN_CACHE_ROOT": str(self.cache),
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": f"url.file://{self.remotes}/.insteadOf",
                "GIT_CONFIG_VALUE_0": "https://",
            }
        )
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            env=env,
        )


@pytest.fixture()
def remote_env(tmp_path: Path) -> OfflineRemoteEnv:
    return OfflineRemoteEnv(tmp_path)


def parse_kv(stdout: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in stdout.strip().splitlines():
        k, v = line.split(": ", 1)
        out[k] = v
    return out


def test_help_and_missing_args(remote_env: OfflineRemoteEnv) -> None:
    no_args = remote_env.run_checkout()
    assert no_args.returncode == 1
    assert "Usage: checkout.sh" in no_args.stdout

    help_res = remote_env.run_checkout("--help")
    assert help_res.returncode == 0
    assert "Usage: checkout.sh" in help_res.stdout


@pytest.mark.parametrize(
    ("args", "expected_err"),
    [
        (["--path-only"], "repository is required"),
        (["acme/demo", "--update-interval"], "--update-interval expects a value"),
        (["acme/demo", "--update-interval", "abc"], "non-negative integer"),
        (["acme/demo", "extra-arg"], "unexpected argument"),
        (["not-a-repo"], "unsupported repository format"),
        (["https://github.com/onlyorg"], "must contain at least org/repo"),
    ],
)
def test_invalid_arguments_and_repo_formats(
    remote_env: OfflineRemoteEnv, args: list[str], expected_err: str
) -> None:
    res = remote_env.run_checkout(*args)
    assert res.returncode != 0
    assert expected_err in res.stderr


@pytest.mark.parametrize(
    "repo_spec",
    [
        "acme/demo",
        "  acme/demo  ",
        "github.com/acme/demo",
        "https://github.com/acme/demo",
        "https://github.com/acme/demo.git",
        "https://github.com/acme/demo/tree/main/src?tab=readme#top",
        "https://github.com/acme/demo/pull/42",
        "git@github.com:acme/demo.git",
        "ssh://git@github.com/acme/demo.git",
    ],
)
def test_repo_format_normalization(remote_env: OfflineRemoteEnv, repo_spec: str) -> None:
    remote_env.create_repo("github.com", "acme", "demo")
    expected_path = remote_env.cache / "github.com" / "acme" / "demo"

    res = remote_env.run_checkout(repo_spec, "--path-only")
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip() == str(expected_path)
    assert (expected_path / ".git").is_dir()
    assert (expected_path / "README.md").read_text() == "v1\n"


def test_nested_subgroup_and_custom_default_host(remote_env: OfflineRemoteEnv) -> None:
    remote_env.create_repo("gitlab.example.com", "group/subgroup", "service")
    res = remote_env.run_checkout("https://gitlab.example.com/group/subgroup/service.git")
    assert res.returncode == 0, res.stderr
    kv = parse_kv(res.stdout)
    assert kv["repo"] == "gitlab.example.com/group/subgroup/service"
    assert kv["path"] == str(remote_env.cache / "gitlab.example.com" / "group" / "subgroup" / "service")
    assert kv["state"] == "cloned"

    remote_env.create_repo("code.example.com", "team", "app")
    custom = remote_env.run_checkout(
        "team/app", extra_env={"LIBRARIAN_DEFAULT_HOST": "code.example.com"}
    )
    assert custom.returncode == 0, custom.stderr
    assert parse_kv(custom.stdout)["repo"] == "code.example.com/team/app"


def test_clone_throttle_and_force_update(remote_env: OfflineRemoteEnv) -> None:
    seed = remote_env.create_repo("github.com", "acme", "demo", "v1\n")

    first = remote_env.run_checkout("acme/demo")
    assert first.returncode == 0, first.stderr
    kv1 = parse_kv(first.stdout)
    assert kv1["state"] == "cloned"
    assert kv1["update"] == "fetched"
    assert kv1["fast_forward"] == "fast-forwarded"
    checkout_path = Path(kv1["path"])
    assert (checkout_path / ".git" / "librarian-last-fetch").is_file()

    # Push a new commit upstream
    new_sha = remote_env.push_update(seed, "README.md", "v2\n", "second commit")

    # Within default 300s interval: skipped
    second = remote_env.run_checkout("acme/demo")
    assert second.returncode == 0, second.stderr
    kv2 = parse_kv(second.stdout)
    assert kv2["state"] == "existing"
    assert kv2["update"] == "skipped"
    assert kv2["fast_forward"] == "not-attempted"
    assert (checkout_path / "README.md").read_text() == "v1\n"

    # --force-update fetches and fast-forwards
    third = remote_env.run_checkout("acme/demo", "--force-update")
    assert third.returncode == 0, third.stderr
    kv3 = parse_kv(third.stdout)
    assert kv3["state"] == "existing"
    assert kv3["update"] == "fetched"
    assert kv3["fast_forward"] == "fast-forwarded"
    assert (checkout_path / "README.md").read_text() == "v2\n"
    assert _git(checkout_path, "rev-parse", "HEAD").stdout.strip() == new_sha

    # --update-interval 0 also forces a fetch without --force-update
    remote_env.push_update(seed, "README.md", "v3\n", "third commit")
    fourth = remote_env.run_checkout("acme/demo", "--update-interval", "0")
    assert fourth.returncode == 0, fourth.stderr
    kv4 = parse_kv(fourth.stdout)
    assert kv4["update"] == "fetched"
    assert kv4["fast_forward"] == "fast-forwarded"
    assert (checkout_path / "README.md").read_text() == "v3\n"


def test_fast_forward_skips_when_dirty(remote_env: OfflineRemoteEnv) -> None:
    seed = remote_env.create_repo("github.com", "acme", "dirty", "v1\n")
    first = remote_env.run_checkout("acme/dirty")
    assert first.returncode == 0, first.stderr
    checkout_path = Path(parse_kv(first.stdout)["path"])

    remote_env.push_update(seed, "README.md", "v2\n", "upstream change")
    (checkout_path / "README.md").write_text("local edit\n")

    res = remote_env.run_checkout("acme/dirty", "--force-update")
    assert res.returncode == 0, res.stderr
    kv = parse_kv(res.stdout)
    assert kv["update"] == "fetched"
    assert kv["fast_forward"] == "skipped-dirty"
    assert (checkout_path / "README.md").read_text() == "local edit\n"


def test_fast_forward_skips_when_diverged(remote_env: OfflineRemoteEnv) -> None:
    seed = remote_env.create_repo("github.com", "acme", "diverged", "v1\n")
    first = remote_env.run_checkout("acme/diverged")
    assert first.returncode == 0, first.stderr
    checkout_path = Path(parse_kv(first.stdout)["path"])

    remote_env.push_update(seed, "upstream.txt", "up\n", "upstream commit")
    (checkout_path / "local.txt").write_text("local\n")
    _git(checkout_path, "add", "local.txt")
    _git(checkout_path, "commit", "-m", "local diverging commit")

    res = remote_env.run_checkout("acme/diverged", "--force-update")
    assert res.returncode == 0, res.stderr
    kv = parse_kv(res.stdout)
    assert kv["update"] == "fetched"
    assert kv["fast_forward"] == "skipped-non-ff"
    assert (checkout_path / "local.txt").is_file()


def test_fast_forward_skips_when_detached_head(remote_env: OfflineRemoteEnv) -> None:
    remote_env.create_repo("github.com", "acme", "detached", "v1\n")
    first = remote_env.run_checkout("acme/detached")
    assert first.returncode == 0, first.stderr
    checkout_path = Path(parse_kv(first.stdout)["path"])

    _git(checkout_path, "checkout", "--detach", "HEAD")

    res = remote_env.run_checkout("acme/detached", "--force-update")
    assert res.returncode == 0, res.stderr
    kv = parse_kv(res.stdout)
    assert kv["update"] == "fetched"
    assert kv["fast_forward"] == "skipped-no-upstream"


def test_normalizes_origin_url_on_existing_checkout(remote_env: OfflineRemoteEnv) -> None:
    remote_env.create_repo("github.com", "acme", "reurl", "v1\n")
    first = remote_env.run_checkout("acme/reurl")
    assert first.returncode == 0, first.stderr
    checkout_path = Path(parse_kv(first.stdout)["path"])

    _git(checkout_path, "remote", "set-url", "origin", "git@github.com:acme/reurl.git")

    second = remote_env.run_checkout("acme/reurl")
    assert second.returncode == 0, second.stderr
    origin_url = _git(checkout_path, "remote", "get-url", "origin").stdout.strip()
    assert origin_url == "https://github.com/acme/reurl.git"
