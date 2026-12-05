"""A %pane_id target must address that pane, never be prefixed with the session.

Throwaway tmux server on a private socket; the real tmux is never touched.
"""
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


@unittest.skipUnless(shutil.which("tmux"), "tmux not installed")
class PaneIdTargetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tmux-paneid-test-")
        self.sock = os.path.join(self.tmp, "sock")
        self.tmux("new-session", "-d", "-s", "t", "-x", "120", "-y", "40", "bash --norc")
        self.tmux("new-window", "-t", "t:1", "bash --norc")
        self.target = self.tmux("display-message", "-p", "-t", "t:1.0", "#{pane_id}").strip()
        self.tmux("select-window", "-t", "t:0")  # the target is not in the current window
        self.addCleanup(self.cleanup)

    def cleanup(self):
        subprocess.run(["tmux", "-S", self.sock, "kill-server"], capture_output=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def tmux(self, *args):
        r = subprocess.run(["tmux", "-S", self.sock, "-f", "/dev/null", *args],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f"tmux {args}: {r.stderr}")
        return r.stdout

    def test_read_by_pane_id_reads_that_pane(self):
        self.tmux("send-keys", "-t", self.target, "echo MARK-IN-PANE-ID", "Enter")
        time.sleep(0.5)
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env["TMUX"] = f"{self.sock},1,0"  # inside session t, attached to window 0
        r = subprocess.run(["bash", str(SCRIPTS / "tmux-read.sh"), "-S", self.sock, self.target],
                           capture_output=True, text=True, env=env, timeout=20)
        self.assertIn("MARK-IN-PANE-ID", r.stdout, r.stderr)


if __name__ == "__main__":
    unittest.main()
