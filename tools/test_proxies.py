#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Drift guards and nominal tests for the Matt Pocock proxy commands."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parent.parent
CACHE = Path(
    os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")
) / "agent-skills" / "mattpocock"

NEW_COMMANDS = {
    # command -> backing skill
    "retro": "retro",
    "handoff": "handoff",
    "triage": "triage",
    "implement": "implement",
    "implement-spec": "implement-spec",
    "improve-arch": "improve-codebase-architecture",
    "wait-what": "wait-what",
    "to-questionnaire": "to-questionnaire",
    "wayfinder": "wayfinder",
    "scaffold": "scaffold",
    "prove": "prove",
}
# to-tickets was a verbatim copy; it is now a proxy like the rest
PROXY_SKILLS = sorted((set(NEW_COMMANDS.values()) - {"scaffold", "prove"}) | {"to-tickets"})
BASE_RE = re.compile(
    r"\*\*Base definition:\*\* Inherits from .*? cached in "
    r"\$\{XDG_CACHE_HOME:-~/\.cache\}/agent-skills/mattpocock/(skills/[\w-]+/[\w-]+/SKILL\.md)"
)


def registry() -> dict[str, dict]:
    data = json.loads((REPO / "commands.json").read_text(encoding="utf-8"))
    return {c["name"]: c for c in data["commands"]}


def pi_expand(template: str, args: str) -> str:
    """Mimic pi's prompt-template argument substitution ($@ and $ARGUMENTS)."""
    body = template.split("---", 2)[2]
    return body.replace("$ARGUMENTS", args).replace("$@", args)


class TestPiPromptArgs(unittest.TestCase):
    def test_no_mustache_args_in_pi_prompts(self) -> None:
        offenders = [
            p.name
            for p in (REPO / "commands/pi/prompts").glob("*.md")
            if "{{args}}" in p.read_text(encoding="utf-8")
        ]
        self.assertEqual(offenders, [])

    def test_every_pi_prompt_carries_args(self) -> None:
        for p in (REPO / "commands/pi/prompts").glob("*.md"):
            out = pi_expand(p.read_text(encoding="utf-8"), "SENTINEL-ARGS")
            self.assertIn("SENTINEL-ARGS", out, p.name)


class TestProxyBaseDefinition(unittest.TestCase):
    def test_every_proxy_declares_base_definition(self) -> None:
        for skill in PROXY_SKILLS:
            text = (REPO / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertRegex(text, BASE_RE, skill)

    def test_every_base_definition_path_resolves(self) -> None:
        if not (CACHE / "skills").is_dir():
            if os.environ.get("CI"):
                self.fail(f"upstream cache missing in CI: run make sync-upstream ({CACHE})")
            self.skipTest(f"upstream cache missing: refresh the clone with git pull ({CACHE})")
        checked = 0
        for skill_md in (REPO / "skills").glob("*/SKILL.md"):
            m = BASE_RE.search(skill_md.read_text(encoding="utf-8"))
            if m:
                checked += 1
                self.assertTrue((CACHE / m.group(1)).is_file(), f"{skill_md}: {m.group(1)}")
        self.assertGreaterEqual(checked, len(PROXY_SKILLS))


class TestRefreshCommand(unittest.TestCase):
    def test_refresh_command_names_the_cache_path(self) -> None:
        for skill in PROXY_SKILLS:
            text = (REPO / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("make sync-upstream", text, skill)
            self.assertNotIn('git -C "/agent-skills', text, skill)

    def test_make_sync_upstream_target_exists(self) -> None:
        self.assertRegex((REPO / "Makefile").read_text(encoding="utf-8"), r"(?m)^sync-upstream:")


class TestPiPromptInstructions(unittest.TestCase):
    def test_pi_prompt_carries_registry_instructions(self) -> None:
        for name, cmd in registry().items():
            first = (cmd.get("instructions") or [None])[0]
            if first and cmd.get("pi_extension", True) is not False:
                text = (REPO / f"commands/pi/prompts/{name}.md").read_text(encoding="utf-8")
                self.assertIn(first, text, name)


class TestCiWorkflow(unittest.TestCase):
    def test_workflow_syncs_upstream_then_runs_make_test_with_ci(self) -> None:
        wf = REPO / ".github/workflows/test.yml"
        self.assertTrue(wf.is_file(), "missing CI workflow")
        text = wf.read_text(encoding="utf-8")
        self.assertIn("CI: \"1\"", text)
        self.assertLess(text.index("make sync-upstream"), text.index("make test"))


class TestNewCommands(unittest.TestCase):
    def test_commands_registered_and_generated(self) -> None:
        reg = registry()
        for name, skill in NEW_COMMANDS.items():
            self.assertIn(name, reg)
            self.assertEqual(reg[name]["skill"], skill)
            self.assertTrue((REPO / f"commands/claude/{name}.md").is_file(), name)
            native = reg[name].get("pi_extension", True) is False  # pi-extensions owns the Pi side
            for pi_file in (f"commands/pi/prompts/{name}.md", f"commands/pi/extensions/{name}-command.ts"):
                self.assertEqual((REPO / pi_file).is_file(), not native, pi_file)

    def test_no_resume_command(self) -> None:
        self.assertNotIn("resume", registry())

    def test_skill_frontmatter_valid(self) -> None:
        for skill in set(NEW_COMMANDS.values()):
            text = (REPO / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            m = re.match(r"---\nname: (.+)\ndescription: (.+)\n(?:.*\n)*?---\n", text)
            self.assertIsNotNone(m, skill)
            self.assertEqual(m.group(1).strip(), skill)
            self.assertLess(len(text.splitlines()), 500, skill)


class TestScaffold(unittest.TestCase):
    script = REPO / "skills/scaffold/scripts/scaffold.py"

    def run_scaffold(self, target: Path, *extra: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.script), "--target", str(target), "--name", "demo", *extra],
            capture_output=True, text=True,
        )

    def test_l1_files_produced(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            r = self.run_scaffold(Path(d))
            self.assertEqual(r.returncode, 0, r.stderr)
            for f in [
                "catalog-info.yaml", "AGENTS.md", "GLOSSARY.md", "README.md", "CODEOWNERS",
                "product/vision.md", "architecture/context-map.md",
                "architecture/ADRs/ADR-0000-template.md",
            ]:
                self.assertTrue((Path(d) / f).is_file(), f)
            cat = (Path(d) / "catalog-info.yaml").read_text()
            self.assertIn('name: "demo"', cat)
            self.assertIn('level: "L1"', cat)
            self.assertIn("# demo", (Path(d) / "README.md").read_text())

    def test_existing_files_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "README.md").write_text("mine")
            r = self.run_scaffold(Path(d))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((Path(d) / "README.md").read_text(), "mine")
            self.assertIn("skipped", r.stdout)

    def test_l0_is_smaller(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_scaffold(Path(d), "--level", "L0").returncode, 0)
            self.assertTrue((Path(d) / "catalog-info.yaml").is_file())
            self.assertFalse((Path(d) / "product/vision.md").exists())
            self.assertIn('level: "L0"', (Path(d) / "catalog-info.yaml").read_text())

    def test_vendored_spec_present(self) -> None:
        ref = REPO / "skills/scaffold/references/declarative-repository"
        for f in ["README.md", "GLOSSARY.md", "ADRs", "spec/rules.md", "template/AGENTS.md"]:
            self.assertTrue((ref / f).exists(), f)


class TestHandoff(unittest.TestCase):
    script = REPO / "skills/handoff/scripts/handoff.py"

    def run_handoff(self, cache: str, *args: str, stdin: str = "") -> subprocess.CompletedProcess:
        env = {**os.environ, "XDG_CACHE_HOME": cache}
        return subprocess.run(
            [sys.executable, str(self.script), *args],
            input=stdin, capture_output=True, text=True, env=env, cwd=REPO,
        )

    def test_write_then_load_finds_it(self) -> None:
        with tempfile.TemporaryDirectory() as cache:
            w = self.run_handoff(cache, "write", "--title", "demo work", "--todo", "abc",
                                 stdin="Body about SENTINEL-BODY\n")
            self.assertEqual(w.returncode, 0, w.stderr)
            path = Path(w.stdout.strip().splitlines()[-1])
            self.assertTrue(path.is_file())
            self.assertTrue(str(path).startswith(cache), "must not write outside the cache")
            self.assertNotIn("/tmp/", str(path).replace(cache, ""))
            lst = self.run_handoff(cache, "load")
            self.assertIn(path.name, lst.stdout)
            got = self.run_handoff(cache, "load", "1")
            self.assertEqual(got.returncode, 0, got.stderr)
            self.assertIn("SENTINEL-BODY", got.stdout)
            self.assertIn("Reconcile", got.stdout)

    def test_list_newest_first(self) -> None:
        with tempfile.TemporaryDirectory() as cache:
            first = self.run_handoff(cache, "write", "--title", "older", stdin="a")
            second = self.run_handoff(cache, "write", "--title", "newer", stdin="b")
            names = [Path(p.stdout.strip().splitlines()[-1]).name for p in (first, second)]
            lines = [l for l in self.run_handoff(cache, "load").stdout.splitlines() if names[0] in l or names[1] in l]
            self.assertIn(names[1], lines[0])

    def test_no_handoffs_message(self) -> None:
        with tempfile.TemporaryDirectory() as cache:
            r = self.run_handoff(cache, "load")
            self.assertEqual(r.returncode, 0)
            self.assertIn("No handoffs", r.stdout)

    def test_handoff_via_the_command_round_trips(self) -> None:
        """/handoff via the command: expand the pi prompt, then run the exact
        invocations the skill it names documents, write then load."""
        prompt = pi_expand((REPO / "commands/pi/prompts/handoff.md").read_text(encoding="utf-8"), "--load")
        self.assertIn("`handoff` skill", prompt)
        self.assertIn("--load", prompt)
        skill = (REPO / "skills/handoff/SKILL.md").read_text(encoding="utf-8")
        write_cmd = re.search(r"^(uv run skills/handoff/scripts/handoff\.py write .*)$", skill, re.M)
        load_cmd = re.search(r"`(uv run skills/handoff/scripts/handoff\.py load)`", skill)
        self.assertTrue(write_cmd and load_cmd, "skill must document write and load commands")
        write = write_cmd.group(1).replace("<short title>", "via command").replace("<id>", "abc").replace("<skill,skill>", "retro")
        with tempfile.TemporaryDirectory() as cache:
            env = {**os.environ, "XDG_CACHE_HOME": cache}
            w = subprocess.run(["bash", "-c", write.rsplit("<<", 1)[0] + "<<'BODY'\nSENTINEL-VIA-COMMAND\nBODY\n"],
                               capture_output=True, text=True, env=env, cwd=REPO)
            self.assertEqual(w.returncode, 0, w.stderr)
            listed = subprocess.run(["bash", "-c", load_cmd.group(1)], capture_output=True, text=True, env=env, cwd=REPO)
            self.assertEqual(listed.returncode, 0, listed.stderr)
            self.assertIn("via-command", listed.stdout.lower().replace(" ", "-"))
            got = subprocess.run(["bash", "-c", load_cmd.group(1) + " 1"], capture_output=True, text=True, env=env, cwd=REPO)
            self.assertIn("SENTINEL-VIA-COMMAND", got.stdout)


    def test_handoff_via_the_command(self) -> None:
        """Drive /handoff through its command surfaces, not the script alone."""
        pi_prompt = (REPO / "commands/pi/prompts/handoff.md").read_text(encoding="utf-8")
        claude_cmd = (REPO / "commands/claude/handoff.md").read_text(encoding="utf-8")
        ext = (REPO / "commands/pi/extensions/handoff-command.ts").read_text(encoding="utf-8")
        for body in (pi_prompt, claude_cmd):
            self.assertIn("skills/handoff/scripts/handoff.py", body)
            self.assertIn("never /tmp", body)
        # the pi prompt carries the user's args, so `--load` reaches the skill
        self.assertIn("--load", pi_expand(pi_prompt, "--load"))
        # the extension forwards the user's args verbatim to the skill
        self.assertIn("/skill:handoff ${query}", ext)
        # the script the command names is the one that works: write then load
        named = re.search(r"via (skills/handoff/scripts/handoff\.py)", pi_prompt).group(1)
        self.assertEqual(REPO / named, self.script)
        with tempfile.TemporaryDirectory() as cache:
            w = self.run_handoff(cache, "write", "--title", "via command", stdin="CMD-BODY\n")
            self.assertEqual(w.returncode, 0, w.stderr)
            got = self.run_handoff(cache, "load", "1")
            self.assertIn("CMD-BODY", got.stdout)
        # the skill documents the `load` subcommand that `--load` maps to
        self.assertIn("handoff.py load", (REPO / "skills/handoff/SKILL.md").read_text())


if __name__ == "__main__":
    unittest.main()
