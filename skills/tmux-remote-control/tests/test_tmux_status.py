"""Offline tests for scripts/tmux-status.py and scripts/tmux-status.sh.

Tests tmux-status.py directly over stdin/stdout and tests tmux-status.sh with a
fake tmux binary on PATH so real tmux is never touched.
"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
STATUS_PY = SCRIPTS / "tmux-status.py"
STATUS_SH = SCRIPTS / "tmux-status.sh"

FAKE_TMUX = textwrap.dedent(
    """\
    #!/usr/bin/env python3
    import json
    import os
    import sys

    args = sys.argv[1:]
    with open(os.environ["FAKE_TMUX_LOG"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps(args) + "\\n")

    cfg = json.loads(os.environ["FAKE_TMUX_CONFIG"])

    cmd = list(args)
    if len(cmd) >= 2 and cmd[0] == "-S":
        cmd = cmd[2:]

    if cmd[:2] == ["display-message", "-p"]:
        rest = cmd[2:]
        if rest == ["#{session_name}"]:
            session = cfg.get("current_session")
            if session:
                print(session)
                sys.exit(0)
            sys.exit(1)
        if len(rest) == 3 and rest[0] == "-t" and rest[2] == "#{pane_id}":
            pane_id = cfg.get("targets", {}).get(rest[1])
            if pane_id:
                print(pane_id)
                sys.exit(0)
            sys.exit(1)

    if cmd and cmd[0] == "capture-pane":
        sys.stdout.write(cfg.get("capture", ""))
        sys.exit(0)

    sys.exit(1)
    """
)


class TmuxStatusPyTest(unittest.TestCase):
    def run_py(self, text, *args):
        return subprocess.run(
            [sys.executable, str(STATUS_PY), *args],
            input=text,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def test_full_tier_dedups_and_cooks_tui_chrome(self):
        raw = (
            "  ────────────────────────\n"
            "  Spinner...\n"
            "  Spinner...\n"
            "  Tool output (ctrl+o to expand)\n"
            "  Diff ready (ctrl+r to review)\n"
            "    indented code\n"
            "\n"
            "\n"
            "\n"
            "  Done\n"
            "\n"
            "\n"
        )
        r = self.run_py(raw, "--tier", "full")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            r.stdout,
            "Spinner...\n"
            "Tool output\n"
            "Diff ready\n"
            "  indented code\n"
            "\n"
            "Done\n",
        )

    def test_status_tier_limits_to_last_30_cooked_lines(self):
        raw = "".join(f"  line-{i:03d}\n" for i in range(60))
        r = self.run_py(raw, "--tier", "status")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertEqual(len(lines), 30)
        self.assertEqual(lines[0], "line-030")
        self.assertEqual(lines[-1], "line-059")

    def test_turn_tier_isolates_last_completed_turn(self):
        raw = (
            "❯ first question\n"
            "  first answer line 1\n"
            "  first answer line 2\n"
            "  first answer line 3\n"
            "  first answer line 4\n"
            "❯ second question\n"
            "  second answer line 1\n"
            "  second answer line 2\n"
            "  second answer line 3\n"
            "  second answer line 4\n"
            "❯ \n"
        )
        r = self.run_py(raw, "--tier", "turn")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("first question", r.stdout)
        self.assertIn("❯ second question", r.stdout)
        self.assertIn("second answer line 4", r.stdout)
        self.assertFalse(r.stdout.strip().endswith("❯"))

    def test_turn_tier_falls_back_when_no_signatures_found(self):
        raw = "".join(f"plain line {i}\n" for i in range(50))
        r = self.run_py(raw, "--tier", "turn")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertEqual(len(lines), 30)
        self.assertEqual(lines[-1], "plain line 49")

    def test_empty_input_produces_empty_output(self):
        r = self.run_py("", "--tier", "turn")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, "")


class TmuxStatusShTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tmux-status-sh-test-")
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

        self.bin_dir = Path(self.tmp) / "bin"
        self.bin_dir.mkdir()
        tmux_path = self.bin_dir / "tmux"
        tmux_path.write_text(FAKE_TMUX)
        os.chmod(tmux_path, stat.S_IRWXU)

        self.log_file = Path(self.tmp) / "tmux.log"
        self.cfg = {
            "current_session": "agents",
            "targets": {
                "agents:1.0": "%7",
                "%7": "%7",
            },
            "capture": (
                "❯ old prompt\n"
                "  old body 1\n"
                "  old body 2\n"
                "  old body 3\n"
                "  old body 4\n"
                "❯ latest prompt\n"
                "  latest body (ctrl+o to expand)\n"
                "  latest body (ctrl+o to expand)\n"
                "  latest end\n"
                "  latest done\n"
                "❯ \n"
            ),
        }

    def run_sh(self, *args, tmux_env=None):
        if self.log_file.exists():
            self.log_file.unlink()
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env["PATH"] = f"{self.bin_dir}:{os.environ['PATH']}"
        env["FAKE_TMUX_LOG"] = str(self.log_file)
        env["FAKE_TMUX_CONFIG"] = json.dumps(self.cfg)
        if tmux_env is not None:
            env["TMUX"] = tmux_env
        return subprocess.run(
            ["bash", str(STATUS_SH), *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )

    def logged_calls(self):
        if not self.log_file.exists():
            return []
        return [json.loads(line) for line in self.log_file.read_text().splitlines() if line]

    def test_default_turn_tier_and_bare_target_resolution(self):
        r = self.run_sh("1.0", tmux_env="/tmp/sock,1,0")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("old prompt", r.stdout)
        self.assertIn("❯ latest prompt", r.stdout)
        self.assertIn("latest body\n", r.stdout)
        self.assertNotIn("ctrl+o to expand", r.stdout)
        self.assertEqual(
            self.logged_calls(),
            [
                ["display-message", "-p", "#{session_name}"],
                ["display-message", "-p", "-t", "agents:1.0", "#{pane_id}"],
                ["capture-pane", "-t", "%7", "-p", "-S", "-2000"],
            ],
        )

    def test_pane_id_target_is_not_prefixed_with_session(self):
        r = self.run_sh("%7", tmux_env="/tmp/sock,1,0")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            self.logged_calls(),
            [
                ["display-message", "-p", "-t", "%7", "#{pane_id}"],
                ["capture-pane", "-t", "%7", "-p", "-S", "-2000"],
            ],
        )

    def test_full_tier_custom_lines_and_socket(self):
        r = self.run_sh("-S", "/tmp/custom.sock", "-n", "500", "-t", "full", "agents:1.0")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("❯ old prompt", r.stdout)
        self.assertIn("❯ latest prompt", r.stdout)
        self.assertEqual(
            self.logged_calls(),
            [
                ["-S", "/tmp/custom.sock", "display-message", "-p", "-t", "agents:1.0", "#{pane_id}"],
                ["-S", "/tmp/custom.sock", "capture-pane", "-t", "%7", "-p", "-S", "-500"],
            ],
        )

    def test_invalid_tier_missing_target_and_unknown_target_fail(self):
        r_tier = self.run_sh("-t", "bogus", "agents:1.0")
        self.assertEqual(r_tier.returncode, 1)
        self.assertIn("Invalid tier 'bogus'", r_tier.stderr)

        r_missing = self.run_sh()
        self.assertEqual(r_missing.returncode, 1)
        self.assertIn("Usage: tmux-status.sh", r_missing.stderr)

        r_unknown = self.run_sh("nope:9.9")
        self.assertEqual(r_unknown.returncode, 1)
        self.assertIn("Target 'nope:9.9' not found", r_unknown.stderr)


if __name__ == "__main__":
    unittest.main()
