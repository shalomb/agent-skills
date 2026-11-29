"""tmux-exec.sh must work without flock (macOS/BSD). Run: python3 -m unittest -v tests/test_tmux_exec_noflock.py

TMUX_EXEC_NO_FLOCK=1 forces the mkdir-spinlock fallback used when flock is absent.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "tmux-exec.sh"
REAL_TMUX = shutil.which("tmux")


@unittest.skipUnless(REAL_TMUX, "tmux not installed")
class NoFlockTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tmux-exec-noflock-")
        self.sock = os.path.join(self.tmp, "sock")
        self.shim = os.path.join(self.tmp, "bin")
        os.mkdir(self.shim)
        self.called = os.path.join(self.tmp, "flock-called")
        Path(self.shim, "flock").write_text(f"#!/bin/sh\n: > {self.called}\nexit 1\n")
        os.chmod(os.path.join(self.shim, "flock"), 0o755)
        self.t("new-session", "-d", "-s", "t", "-n", "main", "-x", "120", "-y", "40")
        self.t("new-window", "-d", "-t", "t", "-n", "work", "bash --norc --noprofile -i")
        self.t("new-window", "-d", "-t", "t", "-n", "agent")
        self.agent = self.t("display-message", "-p", "-t", "t:agent", "#{pane_id}").strip()
        self.addCleanup(lambda: (subprocess.run([REAL_TMUX, "-S", self.sock, "kill-server"],
                                                capture_output=True),
                                 shutil.rmtree(self.tmp, ignore_errors=True)))

    def t(self, *a):
        r = subprocess.run([REAL_TMUX, "-S", self.sock, "-f", "/dev/null", *a],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def run_exec(self, cmd):
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env.update(TMUX=f"{self.sock},1,0", TMUX_PANE=self.agent, TMPDIR=self.tmp,
                   TMUX_EXEC_NO_FLOCK="1",
                   PATH=f"{self.shim}:{os.environ['PATH']}")
        return subprocess.run(["bash", str(SCRIPT), "-S", self.sock, "-t", "20", "t:work", cmd],
                              env=env, capture_output=True, text=True, timeout=40)

    def test_runs_twice_without_flock_and_leaves_no_lock(self):
        for word in ("one", "two"):  # second run fails if the first leaked its lock
            r = self.run_exec(f"echo hello-{word}")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(f"hello-{word}", r.stdout)
        self.assertFalse(os.path.exists(self.called), "flock was invoked")
        state = Path(self.tmp, f"tmux-exec-state.{os.getuid()}")
        self.assertEqual([p.name for p in state.glob("*.d")], [])


if __name__ == "__main__":
    unittest.main()
