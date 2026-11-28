#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tests for tools/run-evals.py. No model is ever called: live runs use a fake runner."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "tools/run-evals.py"
EVALS = {
    "skill_name": "demo",
    "evals": [
        {"id": 1, "prompt": "say hi", "expected_output": "greets"},
        {"id": 2, "prompt": "say bye", "expected_output": "farewell"},
    ],
}


def make_skill(root: Path) -> Path:
    skill = root / "demo"
    (skill / "evals").mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: demo\ndescription: d\n---\n")
    (skill / "evals/evals.json").write_text(json.dumps(EVALS))
    return skill


def run(*args: str, cwd: Path = REPO) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=cwd
    )


class TestDryRun(unittest.TestCase):
    def test_plans_both_configs_per_eval_and_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            skill = make_skill(Path(d))
            r = run("--skill", str(skill), "--dry-run")
            self.assertEqual(r.returncode, 0, r.stderr)
            for cfg in ("with_skill", "without_skill"):
                self.assertEqual(r.stdout.count(cfg), 2, r.stdout)
            self.assertFalse((Path(d) / "demo-workspace").exists())

    def test_repo_todo_navigator_has_a_plan(self) -> None:
        r = run("--skill", "skills/todo-navigator", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("without_skill", r.stdout)

    def test_missing_evals_file_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            r = run("--skill", d, "--dry-run")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("evals.json", r.stderr)


class TestLive(unittest.TestCase):
    def test_live_requires_an_explicit_runner(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            skill = make_skill(Path(d))
            r = run("--skill", str(skill), "--live")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("--runner", r.stderr)

    def test_fake_runner_fills_the_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            skill = make_skill(Path(d))
            ws = Path(d) / "ws"
            # runner reads the prompt on stdin; EVAL_SKILL_PATH is set only with the skill
            runner = 'echo "skill=${EVAL_SKILL_PATH:-none} $(cat)"'
            r = run("--skill", str(skill), "--workspace", str(ws), "--live", "--runner", runner)
            self.assertEqual(r.returncode, 0, r.stderr)
            it = ws / "iteration-1"
            with_out = (it / "eval-1/with_skill/outputs/response.txt").read_text()
            base_out = (it / "eval-1/without_skill/outputs/response.txt").read_text()
            self.assertIn(f"skill={skill}", with_out)
            self.assertIn("skill=none", base_out)
            self.assertIn("say hi", base_out)
            timing = json.loads((it / "eval-2/with_skill/timing.json").read_text())
            self.assertIn("duration_ms", timing)
            bench = json.loads((it / "benchmark.json").read_text())
            self.assertEqual(bench["runs"], 4)

    def test_next_iteration_does_not_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            skill = make_skill(Path(d))
            ws = Path(d) / "ws"
            for _ in range(2):
                run("--skill", str(skill), "--workspace", str(ws), "--live", "--runner", "cat")
            self.assertTrue((ws / "iteration-1").is_dir())
            self.assertTrue((ws / "iteration-2").is_dir())


if __name__ == "__main__":
    unittest.main()
