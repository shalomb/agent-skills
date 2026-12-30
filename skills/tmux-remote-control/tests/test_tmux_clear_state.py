"""Offline tests for scripts/tmux-clear-state.sh.

Uses a fake tmux binary on PATH and an isolated TMPDIR so real tmux and real
state directories are never touched.
"""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "tmux-clear-state.sh"

FAKE_TMUX = textwrap.dedent(
    """\
    #!/usr/bin/env python3
    import json
    import os
    import sys

    config = json.loads(os.environ["FAKE_TMUX_CONFIG"])
    args = sys.argv[1:]

    if args[:2] == ["display-message", "-p"]:
        rest = args[2:]
        target = None
        if len(rest) >= 2 and rest[0] == "-t":
            target = rest[1]
            fmt = rest[2]
        else:
            fmt = rest[0]

        if target is None and fmt == "#{session_name}":
            session = config.get("current_session")
            if session:
                print(session)
                sys.exit(0)
            sys.exit(1)

        panes = config.get("panes", {})
        info = panes.get(target)
        if info is None:
            sys.exit(1)

        mapping = {
            "#{pane_id}": info["pane_id"],
            "#{session_name}": info["session"],
            "#{window_index}": str(info["window"]),
            "#{pane_index}": str(info["pane"]),
            "#{pane_current_command}": info["cmd"],
        }
        if fmt in mapping:
            print(mapping[fmt])
            sys.exit(0)
        sys.exit(1)

    sys.exit(1)
    """
)


class TmuxClearStateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tmux-clear-state-test-")
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

        self.bin_dir = Path(self.tmp) / "bin"
        self.bin_dir.mkdir()
        tmux_path = self.bin_dir / "tmux"
        tmux_path.write_text(FAKE_TMUX)
        os.chmod(tmux_path, stat.S_IRWXU)

        self.tmpdir = Path(self.tmp) / "tmp"
        self.tmpdir.mkdir()
        self.state_dir = self.tmpdir / f"tmux-exec-state.{os.getuid()}"

        self.tmux_config = {
            "current_session": "dev",
            "panes": {
                "%11": {
                    "pane_id": "%11",
                    "session": "dev",
                    "window": 1,
                    "pane": 0,
                    "cmd": "bash",
                },
                "dev:1.0": {
                    "pane_id": "%11",
                    "session": "dev",
                    "window": 1,
                    "pane": 0,
                    "cmd": "bash",
                },
                "ops:2.1": {
                    "pane_id": "%22",
                    "session": "ops",
                    "window": 2,
                    "pane": 1,
                    "cmd": "python3",
                },
                "%22": {
                    "pane_id": "%22",
                    "session": "ops",
                    "window": 2,
                    "pane": 1,
                    "cmd": "python3",
                },
            },
        }

    def run_script(self, *args, with_tmux_env=False):
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env["PATH"] = f"{self.bin_dir}:{os.environ['PATH']}"
        env["TMPDIR"] = str(self.tmpdir)
        env["FAKE_TMUX_CONFIG"] = json.dumps(self.tmux_config)
        if with_tmux_env:
            env["TMUX"] = "/tmp/fake-tmux,123,0"
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )

    def write_pane_state(self, pane_num, command="sleep 60", mode="sync"):
        self.state_dir.mkdir(parents=True, exist_ok=True)
        sf = self.state_dir / str(pane_num)
        lf = self.state_dir / f"{pane_num}.lock"
        outf = self.state_dir / f"out.{pane_num}.tmp"
        ecf = self.state_dir / f"ec.{pane_num}.tmp"
        sf.write_text(
            f"command={command}\n"
            f"mode={mode}\n"
            f"started={int(time.time()) - 5}\n"
            f"outfile={outf}\n"
            f"ecfile={ecf}\n"
        )
        lf.write_text("")
        outf.write_text("partial output\n")
        ecf.write_text("0\n")
        return sf, lf, outf, ecf

    def test_help_and_unknown_option(self):
        r_help = self.run_script("--help")
        self.assertEqual(r_help.returncode, 0)
        self.assertIn("Usage: tmux-clear-state.sh", r_help.stderr)

        r_bad = self.run_script("--not-a-flag")
        self.assertEqual(r_bad.returncode, 1)
        self.assertIn("Unknown option: --not-a-flag", r_bad.stderr)

    def test_list_when_state_dir_missing(self):
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("State directory does not exist", r.stdout)

    def test_list_shows_alive_dead_and_orphan_counts(self):
        self.write_pane_state(11, command="pytest -q", mode="sync")
        self.write_pane_state(99, command="make build", mode="async")
        (self.state_dir / "out.orphan1").write_text("stale")
        (self.state_dir / "probe.orphan2").write_text("stale")

        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("pane %11  dev:1.0  [current cmd: bash]", r.stdout)
        self.assertIn("command : pytest -q", r.stdout)
        self.assertIn("pane %99 [DEAD", r.stdout)
        self.assertIn("command : make build", r.stdout)
        self.assertIn("2 orphaned scratch file(s)", r.stdout)

    def test_clear_specific_target_and_bare_target_with_tmux_env(self):
        sf11, lf11, out11, ec11 = self.write_pane_state(11, command="cmd-11")
        sf22, lf22, out22, ec22 = self.write_pane_state(22, command="cmd-22")

        # Dry run leaves files intact
        r_dry = self.run_script("--dry-run", "ops:2.1")
        self.assertEqual(r_dry.returncode, 0, r_dry.stderr)
        self.assertIn("[dry-run] would remove:", r_dry.stdout)
        for p in (sf22, lf22, out22, ec22):
            self.assertTrue(p.exists())

        # Real clear removes ops:2.1 (%22) files and leaves %11 untouched
        r_ops = self.run_script("ops:2.1")
        self.assertEqual(r_ops.returncode, 0, r_ops.stderr)
        self.assertIn("Done. Pane is now free", r_ops.stdout)
        for p in (sf22, lf22, out22, ec22):
            self.assertFalse(p.exists(), f"expected {p} removed")
        for p in (sf11, lf11, out11, ec11):
            self.assertTrue(p.exists(), f"expected {p} kept")

        # Clearing already-clear target is a clean no-op
        r_again = self.run_script("ops:2.1")
        self.assertEqual(r_again.returncode, 0, r_again.stderr)
        self.assertIn("already clear", r_again.stdout)

        # Bare target resolves via $TMUX current session ("dev:1.0" -> %11)
        r_bare = self.run_script("1.0", with_tmux_env=True)
        self.assertEqual(r_bare.returncode, 0, r_bare.stderr)
        for p in (sf11, lf11, out11, ec11):
            self.assertFalse(p.exists(), f"expected {p} removed")

    def test_clear_orphans_preserves_referenced_files(self):
        sf11, lf11, out11, ec11 = self.write_pane_state(11)
        orphan_out = self.state_dir / "out.orphan"
        orphan_ec = self.state_dir / "ec.orphan"
        orphan_probe = self.state_dir / "probe.orphan"
        for p in (orphan_out, orphan_ec, orphan_probe):
            p.write_text("junk")

        r = self.run_script("--orphans")
        self.assertEqual(r.returncode, 0, r.stderr)
        for p in (orphan_out, orphan_ec, orphan_probe):
            self.assertFalse(p.exists(), f"orphan {p} should be removed")
        for p in (sf11, lf11, out11, ec11):
            self.assertTrue(p.exists(), f"active file {p} should be preserved")

    def test_clear_all_removes_dead_panes_and_orphans_only(self):
        sf11, lf11, out11, ec11 = self.write_pane_state(11)
        sf99, lf99, out99, ec99 = self.write_pane_state(99)
        orphan = self.state_dir / "ec.stale"
        orphan.write_text("1")

        r = self.run_script("--all")
        self.assertIn("Clearing state for dead pane %99", r.stdout)

        for p in (sf99, lf99, out99, ec99, orphan):
            self.assertFalse(p.exists(), f"stale file {p} should be removed")
        for p in (sf11, lf11, out11, ec11):
            self.assertTrue(p.exists(), f"alive pane file {p} should be kept")

        # Re-running with no dead panes left succeeds cleanly
        r_clean = self.run_script("--all")
        self.assertEqual(r_clean.returncode, 0, r_clean.stderr)
        self.assertIn("no stale state for dead panes found", r_clean.stdout)

    def test_unknown_target_fails(self):
        r = self.run_script("missing:9.9")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not found", r.stderr)


if __name__ == "__main__":
    unittest.main()
