"""Offline tests for scripts/tmux-dispatch.sh.

Uses a fake tmux binary on PATH that logs every invocation as JSON lines,
never touching a real tmux server.
"""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "tmux-dispatch.sh"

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

    # Strip leading -S <socket> if present when dispatching fake replies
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
        if len(rest) == 3 and rest[0] == "-t":
            # Used by tmux-a2a.py when -w is passed
            pane_info = cfg.get("pane_pid", {}).get(rest[1])
            if pane_info and rest[2] == "#{pane_pid} #{pane_id}":
                print(pane_info)
                sys.exit(0)
            sys.exit(1)

    if cmd and cmd[0] == "list-panes":
        for line in cfg.get("list_panes", []):
            print(line)
        sys.exit(0)

    sys.exit(0)
    """
)


class TmuxDispatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tmux-dispatch-test-")
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

        self.bin_dir = Path(self.tmp) / "bin"
        self.bin_dir.mkdir()
        tmux_path = self.bin_dir / "tmux"
        tmux_path.write_text(FAKE_TMUX)
        os.chmod(tmux_path, stat.S_IRWXU)

        self.log_file = Path(self.tmp) / "tmux.log"
        self.runtime_dir = Path(self.tmp) / "runtime"
        self.runtime_dir.mkdir()
        os.chmod(self.runtime_dir, 0o700)

        self.cfg = {
            "current_session": "work",
            "list_panes": ["0 %10", "1 %11"],
            "pane_pid": {"work:2.1": "999999 %11"},
        }

    def run_script(self, *args, tmux_env=None, tmux_pane=None):
        if self.log_file.exists():
            self.log_file.unlink()
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env["PATH"] = f"{self.bin_dir}:{os.environ['PATH']}"
        env["FAKE_TMUX_LOG"] = str(self.log_file)
        env["FAKE_TMUX_CONFIG"] = json.dumps(self.cfg)
        env["XDG_RUNTIME_DIR"] = str(self.runtime_dir)
        if tmux_env is not None:
            env["TMUX"] = tmux_env
        if tmux_pane is not None:
            env["TMUX_PANE"] = tmux_pane
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )

    def logged_calls(self):
        if not self.log_file.exists():
            return []
        return [json.loads(line) for line in self.log_file.read_text().splitlines() if line]

    def test_inline_brief_sets_buffer_pastes_and_submits(self):
        r = self.run_script("-s", "0", "work:2.1", "run the test suite")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            self.logged_calls(),
            [
                ["set-buffer", "--", "run the test suite"],
                ["paste-buffer", "-t", "work:2.1"],
                ["send-keys", "-t", "work:2.1", "Enter"],
            ],
        )

    def test_file_brief_loads_buffer_and_missing_file_fails(self):
        brief_path = Path(self.tmp) / "brief.txt"
        brief_path.write_text("line one\nline two\n")

        r = self.run_script("-s", "0", "-f", str(brief_path), "work:2.1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            self.logged_calls(),
            [
                ["load-buffer", "--", str(brief_path)],
                ["paste-buffer", "-t", "work:2.1"],
                ["send-keys", "-t", "work:2.1", "Enter"],
            ],
        )

        r_missing = self.run_script("-s", "0", "-f", str(Path(self.tmp) / "nope.txt"), "work:2.1")
        self.assertEqual(r_missing.returncode, 1)
        self.assertIn("no such file", r_missing.stderr)

    def test_bare_target_requires_tmux_env_and_qualifies_session(self):
        r_no_env = self.run_script("-s", "0", "2.1", "hello")
        self.assertEqual(r_no_env.returncode, 1)
        self.assertIn("needs $TMUX set", r_no_env.stderr)

        r_ok = self.run_script("-s", "0", "2.1", "hello", tmux_env="/tmp/sock,1,0")
        self.assertEqual(r_ok.returncode, 0, r_ok.stderr)
        self.assertEqual(
            self.logged_calls(),
            [
                ["display-message", "-p", "#{session_name}"],
                ["set-buffer", "--", "hello"],
                ["paste-buffer", "-t", "work:2.1"],
                ["send-keys", "-t", "work:2.1", "Enter"],
            ],
        )

    def test_refuses_dispatch_into_own_pane(self):
        r = self.run_script("-s", "0", "work:2.1", "self-talk", tmux_pane="%11")
        self.assertEqual(r.returncode, 1)
        self.assertIn("refusing to dispatch into the agent's own pane", r.stderr)

        # Different pane succeeds
        r_other = self.run_script("-s", "0", "work:2.0", "peer-talk", tmux_pane="%11")
        self.assertEqual(r_other.returncode, 0, r_other.stderr)

    def test_socket_prefix_and_submit_key_options(self):
        r = self.run_script(
            "-s", "0",
            "-S", "/tmp/custom.sock",
            "-i", "Escape i",
            "-e", "C-m",
            "work:2.1",
            "hello",
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            self.logged_calls(),
            [
                ["-S", "/tmp/custom.sock", "set-buffer", "--", "hello"],
                ["-S", "/tmp/custom.sock", "send-keys", "-t", "work:2.1", "Escape", "i"],
                ["-S", "/tmp/custom.sock", "paste-buffer", "-t", "work:2.1"],
                ["-S", "/tmp/custom.sock", "send-keys", "-t", "work:2.1", "C-m"],
            ],
        )

        # Empty -e omits final send-keys
        r_no_submit = self.run_script("-s", "0", "-e", "", "work:2.1", "draft only")
        self.assertEqual(r_no_submit.returncode, 0, r_no_submit.stderr)
        self.assertEqual(
            self.logged_calls(),
            [
                ["set-buffer", "--", "draft only"],
                ["paste-buffer", "-t", "work:2.1"],
            ],
        )

    def test_wait_option_validation_and_fallbacks(self):
        r_bad = self.run_script("-s", "0", "-w", "abc", "work:2.1", "hi")
        self.assertEqual(r_bad.returncode, 1)
        self.assertIn("whole number of seconds", r_bad.stderr)

        r_with_sock = self.run_script(
            "-s", "0", "-S", "/tmp/custom.sock", "-w", "5", "work:2.1", "hi"
        )
        self.assertEqual(r_with_sock.returncode, 0, r_with_sock.stderr)
        self.assertIn("-w is not supported with -S", r_with_sock.stderr)
        self.assertIn(["-S", "/tmp/custom.sock", "paste-buffer", "-t", "work:2.1"], self.logged_calls())

        # No A2A handshake in isolated XDG_RUNTIME_DIR -> tmux-a2a.py exits 3 -> fallback paste
        r_no_a2a = self.run_script("-s", "0", "-w", "5", "work:2.1", "hi")
        self.assertEqual(r_no_a2a.returncode, 0, r_no_a2a.stderr)
        self.assertIn("no A2A endpoint", r_no_a2a.stderr)
        self.assertIn(["paste-buffer", "-t", "work:2.1"], self.logged_calls())

    def test_bad_usage_exits_nonzero(self):
        r = self.run_script("only-target")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Usage: tmux-dispatch.sh", r.stderr)


if __name__ == "__main__":
    unittest.main()
