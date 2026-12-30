"""Offline tests for scripts/tmux-read.py."""
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "tmux-read.py"


class TmuxReadPyTest(unittest.TestCase):
    def run_filter(self, data):
        if isinstance(data, bytes):
            return subprocess.run(
                [sys.executable, str(SCRIPT)],
                input=data,
                capture_output=True,
                timeout=15,
            )
        return subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=data,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def test_extracts_last_command_output_between_shell_prompts(self):
        pane = (
            "alice@devbox:~/repo$ ls\n"
            "old-file.txt\n"
            "alice@devbox:~/repo$ echo hello\n"
            "\n"
            "hello\n"
            "world\n"
            "\n"
            "alice@devbox:~/repo$ \n"
            "\n"
        )
        r = self.run_filter(pane)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "hello\nworld\n")

    def test_ignores_dollar_signs_in_output_that_lack_prompt_signature(self):
        pane = (
            "alice@devbox:~/repo$ echo '$HOME costs $5'\n"
            "$HOME costs $5\n"
            "second line\n"
            "alice@devbox:~/repo$ \n"
        )
        r = self.run_filter(pane)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "$HOME costs $5\nsecond line\n")

    def test_supports_unicode_and_non_dollar_prompt_terminators(self):
        pane = (
            "~/app ➜ git status\n"
            "On branch main\n"
            "nothing to commit\n"
            "~/app ➜ \n"
        )
        r = self.run_filter(pane)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "On branch main\nnothing to commit\n")

    def test_returns_all_prior_lines_when_no_previous_prompt_exists(self):
        pane = (
            "line 1\n"
            "line 2\n"
            "user@host:~$ \n"
        )
        r = self.run_filter(pane)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "line 1\nline 2\n")

    def test_handles_empty_and_whitespace_input(self):
        for sample in ("", "\n\n   \n"):
            r = self.run_filter(sample)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, "")

    def test_handles_invalid_utf8_gracefully(self):
        r = self.run_filter(b"\xff\xfe\xfd\nnot valid utf-8\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, b"")


if __name__ == "__main__":
    unittest.main()
