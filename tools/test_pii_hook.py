#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tests for tools/hooks/pre-commit, the hook that blocks PII and corporate identifiers.

Each test builds a throwaway git repo, stages a file and runs the real hook with `bash`.
macOS ships BSD grep, which has no -P (PCRE); the hook used to swallow that error and
match nothing, so it passed everything. These tests pin the behaviour that matters:
it blocks what it should, and it refuses to run when it cannot match.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest

HOOKS = Path(__file__).resolve().parent / "hooks"
# A host the hook must flag. Assembled at runtime so this file does not itself contain
# a corporate-looking literal that the hook would (rightly) block when committing it.
CORP_HOST = "megacorp" + ".atlassian" + ".net"
BASH = shutil.which("bash")


def pcre_ripgrep() -> str | None:
    """The first rg on PATH that can run -P; some builds (e.g. cargo defaults) lack PCRE2."""
    for d in os.environ.get("PATH", "").split(os.pathsep):
        rg = Path(d) / "rg"
        if rg.is_file() and os.access(rg, os.X_OK):
            probe = subprocess.run([str(rg), "--no-config", "-P", "x"], input="x\n",
                                   capture_output=True, text=True)
            if probe.returncode == 0:
                return str(rg)
    return None


PCRE_RG = pcre_ripgrep()
FAKE_GREP = """#!/bin/sh
# a grep without PCRE, like macOS BSD grep: reject any -P style flag, defer to the real one otherwise
for arg in "$@"; do
  case "$arg" in -*P*) echo "grep: invalid option -- P" >&2; exit 2;; esac
done
exec "$REAL_GREP" "$@"
"""


def shim(directory: Path, name: str, target: str) -> None:
    path = directory / name
    path.write_text(f'#!/bin/sh\nexec "{target}" "$@"\n')
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class PreCommitHook(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        (self.repo / "tools" / "hooks").mkdir(parents=True)
        for name in ("pre-commit", "pii-patterns"):
            shutil.copy(HOOKS / name, self.repo / "tools" / "hooks" / name)
        self.xdg = self.tmp / "xdg"
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def stage(self, name, text):
        (self.repo / name).write_text(text)
        self.git("add", name)

    def local_patterns(self, text):
        path = self.xdg / "agent-skills" / "pii-patterns-local"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def run_hook(self, path=None):
        env = {**os.environ, "XDG_CONFIG_HOME": str(self.xdg)}
        if path is not None:
            env["PATH"] = path
        done = subprocess.run([BASH, "tools/hooks/pre-commit"], cwd=self.repo, env=env, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    def path_without_pcre_grep(self, with_ripgrep=False):
        """A PATH whose grep rejects -P and which has only the tools the hook needs."""
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / "grep").write_text(FAKE_GREP)
        (bin_dir / "grep").chmod(0o755)
        for tool in ("git", "cat", "head", "dirname", "sed", "tr", "cut"):
            if shutil.which(tool):
                shim(bin_dir, tool, shutil.which(tool))
        if with_ripgrep:
            shim(bin_dir, "rg", PCRE_RG)
        os.environ["REAL_GREP"] = shutil.which("grep")
        self.addCleanup(os.environ.pop, "REAL_GREP", None)
        return str(bin_dir)

    def test_a_corporate_atlassian_host_is_blocked(self):
        self.stage("note.txt", f"see https://{CORP_HOST}/browse/X-1\n")
        code, out = self.run_hook()
        self.assertEqual(code, 1, out)
        self.assertIn("corp-atlassian", out)

    def test_a_placeholder_host_is_allowed(self):
        self.stage("note.txt", "see https://your-org.atlassian.net/browse/X-1\n")
        code, out = self.run_hook()
        self.assertEqual(code, 0, out)

    def test_a_local_pattern_is_applied(self):
        self.local_patterns("company|megacorp\n")
        self.stage("note.txt", "megacorp rules\n")
        code, out = self.run_hook()
        self.assertEqual(code, 1, out)
        self.assertIn("[company]", out)

    def test_a_local_pattern_works_when_the_shared_file_has_no_trailing_newline(self):
        shared = self.repo / "tools" / "hooks" / "pii-patterns"
        shared.write_text(shared.read_text().rstrip("\n"))
        self.local_patterns("company|megacorp\n")
        self.stage("note.txt", "megacorp rules\n")
        code, out = self.run_hook()
        self.assertEqual(code, 1, out)
        self.assertIn("[company]", out)

    def test_an_invalid_pattern_fails_instead_of_matching_nothing(self):
        self.local_patterns("broken|(unclosed\n")
        self.stage("note.txt", "nothing sensitive here\n")
        code, out = self.run_hook()
        self.assertEqual(code, 1, out)
        self.assertIn("invalid pattern", out)

    def test_it_refuses_to_run_without_a_pcre_capable_tool(self):
        self.stage("note.txt", "megacorp rules\n")
        code, out = self.run_hook(self.path_without_pcre_grep())
        self.assertEqual(code, 1, out)
        self.assertIn("PCRE", out)

    def test_an_empty_commit_is_not_blocked_when_the_tool_is_missing(self):
        code, out = self.run_hook(self.path_without_pcre_grep())
        self.assertEqual(code, 0, out)

    @unittest.skipUnless(PCRE_RG, "no ripgrep with PCRE2 support installed")
    def test_it_falls_back_to_ripgrep_when_grep_has_no_pcre(self):
        self.local_patterns("company|megacorp\n")
        self.stage("note.txt", "megacorp rules\n")
        code, out = self.run_hook(self.path_without_pcre_grep(with_ripgrep=True))
        self.assertEqual(code, 1, out)
        self.assertIn("[company]", out)


if __name__ == "__main__":
    unittest.main()
