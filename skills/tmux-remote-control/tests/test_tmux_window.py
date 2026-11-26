"""Tests for scripts/tmux-window.sh. Run: python3 -m unittest -v tests/test_tmux_window.py  (from the skill dir)

Each test gets a throwaway tmux server on a private socket; the real tmux is never touched.
The "agent" is the pane of window 0 (named "main"); the script learns it from $TMUX_PANE.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "tmux-window.sh"


@unittest.skipUnless(shutil.which("tmux"), "tmux not installed")
class WindowScriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tmux-window-test-")
        self.sock = os.path.join(self.tmp, "sock")
        self.tmux("new-session", "-d", "-s", "t", "-n", "main", "-x", "120", "-y", "40")
        self.agent_pane = self.tmux("display-message", "-p", "-t", "t:main", "#{pane_id}").strip()
        self.addCleanup(self.cleanup)

    def cleanup(self):
        subprocess.run(["tmux", "-S", self.sock, "kill-server"], capture_output=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- helpers ----------------------------------------------------------
    def tmux(self, *args):
        r = subprocess.run(["tmux", "-S", self.sock, "-f", "/dev/null", *args],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f"tmux {args}: {r.stderr}")
        return r.stdout

    def run_script(self, *args, pane=None):
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env["TMUX"] = f"{self.sock},1,0"
        env["TMUX_PANE"] = pane or self.agent_pane
        return subprocess.run(["bash", str(SCRIPT), "-S", self.sock, *args],
                              capture_output=True, text=True, env=env)

    def ok(self, *args, **kw):
        r = self.run_script(*args, **kw)
        self.assertEqual(r.returncode, 0, f"{args}: {r.stderr}")
        return r.stdout.strip()

    REASON = "needs a long-lived pane for the test run"

    @staticmethod
    def token_from(text):
        m = re.search(r"--confirm ([0-9a-f]{6})\b", text)
        assert m, f"no token in challenge: {text!r}"
        return m.group(1)

    def challenge(self, *args):
        """First call: expect the challenge (exit 3) and return its token."""
        r = self.run_script(*args)
        self.assertEqual(r.returncode, 3, f"{args}: {r.stderr}")
        return self.token_from(r.stderr)

    def make(self, *args):
        """Create something the way an agent must: take the challenge, then confirm it.
        A request that needs no challenge (the name already exists) succeeds at once."""
        r = self.run_script(*args)
        if r.returncode == 3:
            token = self.token_from(r.stderr)
            r = self.run_script(*args, "--confirm", token, "--reason", self.REASON)
        self.assertEqual(r.returncode, 0, f"{args}: {r.stderr}")
        return r.stdout.strip()

    def windows(self):
        out = self.tmux("list-windows", "-t", "t", "-F", "#{window_index}:#{window_name}")
        return out.split()

    def current_window(self):
        return self.tmux("display-message", "-p", "-t", "t", "#{window_index}").strip()

    # -- new --------------------------------------------------------------
    def test_new_creates_named_window_and_prints_target(self):
        target = self.make("new", "tf-plan")
        self.assertRegex(target, r"^\d+\.\d+$")
        self.assertIn(f"{target.split('.')[0]}:tf-plan", self.windows())

    def test_new_is_detached_and_keeps_focus(self):
        before = self.current_window()
        self.make("new", "gdb")
        self.assertEqual(self.current_window(), before)

    def test_new_is_idempotent_by_name(self):
        first = self.make("new", "repl")
        second = self.make("new", "repl")
        self.assertEqual(first, second)
        self.assertEqual(sum(w.endswith(":repl") for w in self.windows()), 1)

    def test_new_does_not_hijack_a_users_window_with_the_same_name(self):
        r = self.run_script("new", "main")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not created by an agent", r.stderr)

    def test_new_respects_start_directory(self):
        target = self.make("new", "cwd", "-c", self.tmp)
        path = self.tmux("display-message", "-p", "-t", f"t:{target}", "#{pane_current_path}").strip()
        self.assertEqual(os.path.realpath(path), os.path.realpath(self.tmp))

    def test_new_does_not_rename_back_automatically(self):
        target = self.make("new", "keep")
        opt = self.tmux("show-options", "-w", "-t", f"t:{target}", "automatic-rename").strip()
        self.assertTrue(opt.endswith("off"), opt)

    # -- the challenge ------------------------------------------------------
    def test_first_call_only_challenges_and_creates_nothing(self):
        r = self.run_script("new", "gdb")
        self.assertEqual(r.returncode, 3)
        self.assertEqual(len(self.windows()), 1)
        self.assertEqual(r.stdout.strip(), "")
        for needle in ("Must you", "gdb", "tmux-list.sh", "tmux-exec.sh", "--reason"):
            self.assertIn(needle, r.stderr)

    def test_split_is_challenged_too(self):
        r = self.run_script("split", "logs")
        self.assertEqual(r.returncode, 3)
        self.assertEqual(len(self.tmux("list-panes", "-t", "t:0", "-F", "x").split()), 1)

    def test_confirm_with_token_and_reason_creates_it(self):
        token = self.challenge("new", "gdb")
        out = self.ok("new", "gdb", "--confirm", token, "--reason", self.REASON)
        self.assertRegex(out, r"^\d+\.\d+$")
        self.assertTrue(any(w.endswith(":gdb") for w in self.windows()))

    def test_token_is_single_use(self):
        token = self.challenge("new", "gdb")
        t = self.ok("new", "gdb", "--confirm", token, "--reason", self.REASON)
        self.ok("close", t)
        r = self.run_script("new", "gdb", "--confirm", token, "--reason", self.REASON)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(len(self.windows()), 1)

    def test_token_is_bound_to_the_request(self):
        token = self.challenge("new", "aaa")
        r = self.run_script("new", "bbb", "--confirm", token, "--reason", self.REASON)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(len(self.windows()), 1)

    def test_wrong_token_is_refused_and_spends_the_challenge(self):
        token = self.challenge("new", "gdb")
        bad = self.run_script("new", "gdb", "--confirm", "000000", "--reason", self.REASON)
        self.assertNotEqual(bad.returncode, 0)
        late = self.run_script("new", "gdb", "--confirm", token, "--reason", self.REASON)
        self.assertNotEqual(late.returncode, 0)
        self.assertEqual(len(self.windows()), 1)

    def test_confirm_without_a_challenge_is_refused(self):
        r = self.run_script("new", "gdb", "--confirm", "abcdef", "--reason", self.REASON)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(len(self.windows()), 1)

    def test_a_reason_is_required_and_must_be_a_sentence(self):
        token = self.challenge("new", "gdb")
        for bad in [None, "", "need it", "because"]:
            with self.subTest(reason=bad):
                extra = [] if bad is None else ["--reason", bad]
                r = self.run_script("new", "gdb", "--confirm", token, *extra)
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual(len(self.windows()), 1)
        # a refused reason does not burn the token
        self.ok("new", "gdb", "--confirm", token, "--reason", self.REASON)

    def test_an_expired_token_is_refused(self):
        token = self.challenge("new", "gdb")
        env = dict(os.environ, TMUX_WINDOW_CHALLENGE_TTL="0", TMUX=f"{self.sock},1,0",
                   TMUX_PANE=self.agent_pane)
        r = subprocess.run(["bash", str(SCRIPT), "-S", self.sock, "new", "gdb",
                            "--confirm", token, "--reason", self.REASON],
                           capture_output=True, text=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(len(self.windows()), 1)

    def test_an_existing_agent_window_needs_no_challenge(self):
        first = self.make("new", "repl")
        again = self.run_script("new", "repl")
        self.assertEqual(again.returncode, 0)
        self.assertEqual(again.stdout.strip(), first)

    def test_users_window_is_refused_before_any_challenge(self):
        r = self.run_script("new", "main")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("--confirm", r.stderr)

    # -- name validation ----------------------------------------------------
    def test_missing_name_is_rejected(self):
        r = self.run_script("new")
        self.assertNotEqual(r.returncode, 0)

    def test_bad_names_are_rejected(self):
        for bad in ["bash", "window", "new", "agent", "3", "Has-Caps", "has space",
                    "waytoolonganame123", "-lead", "a_b", ""]:
            with self.subTest(name=bad):
                r = self.run_script("new", bad)
                self.assertNotEqual(r.returncode, 0, f"accepted {bad!r}")
        self.assertEqual(len(self.windows()), 1)  # nothing created

    # -- split --------------------------------------------------------------
    def test_split_creates_named_pane_next_to_the_agent_by_default(self):
        target = self.make("split", "logs")
        win, pane = target.split(".")
        self.assertEqual(win, "0")  # the agent's own window
        title = self.tmux("display-message", "-p", "-t", f"t:{target}", "#{pane_title}").strip()
        self.assertEqual(title, "logs")
        self.assertEqual(len(self.tmux("list-panes", "-t", "t:0", "-F", "x").split()), 2)

    def test_split_is_detached_the_agent_pane_stays_active(self):
        self.make("split", "logs")
        active = self.tmux("display-message", "-p", "-t", "t:0", "#{pane_id}").strip()
        self.assertEqual(active, self.agent_pane)

    def test_split_is_idempotent_by_name(self):
        a = self.make("split", "logs")
        b = self.make("split", "logs")
        self.assertEqual(a, b)
        self.assertEqual(len(self.tmux("list-panes", "-t", "t:0", "-F", "x").split()), 2)

    def test_split_direction_and_size(self):
        target = self.make("split", "side", "-h", "-l", "30%")
        w = int(self.tmux("display-message", "-p", "-t", f"t:{target}", "#{pane_width}"))
        self.assertTrue(30 <= w <= 40, w)  # horizontal, about 30% of 120 columns

    def test_split_into_an_agent_owned_window(self):
        win = self.make("new", "work")
        target = self.make("split", "tail", "-t", win)
        self.assertEqual(target.split(".")[0], win.split(".")[0])

    def test_split_refuses_a_users_window(self):
        self.tmux("new-window", "-d", "-t", "t", "-n", "users")
        idx = [w for w in self.windows() if w.endswith(":users")][0].split(":")[0]
        r = self.run_script("split", "x", "-t", f"{idx}.0")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not created by an agent", r.stderr)

    # -- ls -----------------------------------------------------------------
    def test_ls_lists_only_agent_created_things(self):
        self.tmux("new-window", "-d", "-t", "t", "-n", "users")
        self.make("new", "mine")
        self.make("split", "logs")
        out = self.ok("ls")
        self.assertIn("mine", out)
        self.assertIn("logs", out)
        self.assertNotIn("users", out)
        self.assertNotIn("main", out)

    # -- rename / close ---------------------------------------------------------
    def test_rename_agent_window(self):
        t = self.make("new", "old")
        self.ok("rename", t, "fresh")
        self.assertTrue(any(w.endswith(":fresh") for w in self.windows()))

    def test_rename_refuses_a_users_window(self):
        r = self.run_script("rename", "0.0", "stolen")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("main", self.windows()[0])

    def test_close_by_name_and_by_target(self):
        t = self.make("new", "one")
        self.make("new", "two")
        self.ok("close", t)
        self.ok("close", "two")
        self.assertEqual(len(self.windows()), 1)

    def test_close_a_split_pane_leaves_the_window(self):
        t = self.make("split", "logs")
        self.ok("close", "logs")
        self.assertEqual(len(self.tmux("list-panes", "-t", "t:0", "-F", "x").split()), 1)
        self.assertNotIn(t, self.ok("ls"))

    def test_close_refuses_a_users_window(self):
        r = self.run_script("close", "0.0")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(len(self.windows()), 1)

    def test_close_refuses_the_agents_own_window_even_if_marked(self):
        # an agent that somehow marked its own pane must not kill itself
        self.tmux("set-option", "-p", "-t", self.agent_pane, "@agent-owner", self.agent_pane)
        r = self.run_script("close", "0.0")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(len(self.windows()), 1)

    def test_challenge_creates_its_private_state_dir_without_noise(self):
        fresh = os.path.join(self.tmp, "fresh-tmp")
        os.makedirs(fresh)
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env.update(TMUX=f"{self.sock},1,0", TMUX_PANE=self.agent_pane, TMPDIR=fresh)
        r = subprocess.run(["bash", str(SCRIPT), "-S", self.sock, "new", "scratch"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertNotIn("mkdir", r.stderr)
        d = os.path.join(fresh, f"tmux-window-challenge.{os.getuid()}")
        self.assertTrue(os.path.isdir(d))
        self.assertEqual(oct(os.stat(d).st_mode & 0o777), "0o700")

    # -- cross-server session (-s) -------------------------------------------------
    def run_foreign(self, *args):
        """Caller lives on ANOTHER tmux server: its pane id (%999) is unknown here."""
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env["TMUX_PANE"] = "%999"
        return subprocess.run(["bash", str(SCRIPT), "-S", self.sock, "-s", "t", *args],
                              capture_output=True, text=True, env=env)

    def test_session_flag_creates_a_marked_window_from_a_foreign_pane(self):
        r = self.run_foreign("new", "scratch")
        self.assertEqual(r.returncode, 3, r.stderr)
        tok = self.token_from(r.stderr + r.stdout)
        r = self.run_foreign("new", "scratch", "--confirm", tok, "--reason", self.REASON)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("scratch", self.tmux("list-windows", "-t", "t", "-F", "#{window_name}"))
        owner = self.tmux("display-message", "-p", "-t", "t:scratch", "#{@agent-owner}").strip()
        self.assertEqual(owner, "foreign:%999")

    def test_session_flag_can_close_what_it_made_but_not_users_windows(self):
        self.tmux("new-window", "-d", "-t", "t:", "-n", "userwin")
        self.assertNotEqual(self.run_foreign("close", "userwin").returncode, 0)
        self.assertIn("userwin", self.tmux("list-windows", "-t", "t", "-F", "#{window_name}"))

    def test_session_flag_refuses_split(self):
        r = self.run_foreign("split", "pane1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("split", r.stderr)

    def test_session_flag_unknown_session_fails(self):
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        env["TMUX_PANE"] = "%999"
        r = subprocess.run(["bash", str(SCRIPT), "-S", self.sock, "-s", "nope", "ls"],
                           capture_output=True, text=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("nope", r.stderr)

    # -- environment -------------------------------------------------------------
    def test_requires_running_inside_tmux(self):
        env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
        r = subprocess.run(["bash", str(SCRIPT), "-S", self.sock, "new", "x"],
                           capture_output=True, text=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("TMUX_PANE", r.stderr)

    def test_unknown_subcommand_prints_usage(self):
        r = self.run_script("frobnicate")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Usage", r.stderr)


if __name__ == "__main__":
    unittest.main()
