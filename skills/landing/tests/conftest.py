"""Real temporary git repos with a bare origin; `gh` is a fake on PATH driven by env vars."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "land.py"


@pytest.fixture(scope="session")
def land():
    spec = importlib.util.spec_from_file_location("land", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["land"] = mod
    spec.loader.exec_module(mod)
    return mod


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class Repo:
    """origin (bare) + a main checkout cloned from it."""

    def __init__(self, tmp: Path):
        self.origin = tmp / "origin.git"
        git(tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.path = tmp / "main"
        git(tmp, "clone", "-q", str(self.origin), str(self.path))
        for k, v in (("user.name", "T"), ("user.email", "t@x"), ("commit.gpgsign", "false"), ("core.hooksPath", "/dev/null")):
            git(self.path, "config", k, v)
        self.commit("README", "hi\n", "chore: init")
        git(self.path, "push", "-q", "origin", "main")

    def commit(self, name, text, msg, cwd=None):
        cwd = cwd or self.path
        p = Path(cwd) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        git(cwd, "add", name)
        git(cwd, "commit", "-q", "-m", msg)
        return git(cwd, "rev-parse", "HEAD")

    def worktree(self, branch):
        wt = self.path.parent / f"wt-{branch.replace('/', '-')}"
        git(self.path, "worktree", "add", "-q", "-b", branch, str(wt))
        return wt


@pytest.fixture(autouse=True)
def no_preflight(tmp_path, monkeypatch):
    """The user's installed checks never run in tests."""
    monkeypatch.setenv("LANDING_PREFLIGHT_DIR", str(tmp_path / "no-preflight.d"))


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


@pytest.fixture
def run(land, monkeypatch):
    """Run the CLI in-process from a cwd; returns parsed JSON."""

    def _run(cwd, *args):
        monkeypatch.chdir(cwd)
        out = []
        monkeypatch.setattr(land, "emit", lambda obj: out.append(obj))
        land.main(list(args))
        return out[-1]

    return _run
