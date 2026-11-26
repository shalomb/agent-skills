#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Unit tests for tools/run-evals.py.

No model calls, no tokens: every test here exercises validation and the
--dry-run plan/workspace path only. The real (non-dry-run) runner invocation
is never exercised by these tests.
"""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

_MODULE_PATH = Path(__file__).resolve().parent / "run-evals.py"
_spec = importlib.util.spec_from_file_location("run_evals", _MODULE_PATH)
run_evals = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(run_evals)


def write_evals_json(skill_dir: Path, data: dict) -> None:
    evals_dir = skill_dir / "evals"
    evals_dir.mkdir(parents=True, exist_ok=True)
    (evals_dir / "evals.json").write_text(json.dumps(data))


def valid_evals_payload(n: int = 2) -> dict:
    return {
        "skill_name": "csv-analyzer",
        "evals": [
            {
                "id": i,
                "prompt": f"prompt {i}",
                "expected_output": f"expected {i}",
            }
            for i in range(1, n + 1)
        ],
    }


class RunEvalsCliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.root = Path(self.tmpdir.name)

    def run_main(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = run_evals.main(argv)
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def test_help_documents_all_options(self) -> None:
        with self.assertRaises(SystemExit) as ctx:
            with redirect_stdout(io.StringIO()) as out:
                run_evals.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        text = out.getvalue()
        for flag in (
            "--skill",
            "--runner",
            "--iteration",
            "--eval-id",
            "--dry-run",
        ):
            self.assertIn(flag, text)

    def test_missing_skill_dir_exits_2(self) -> None:
        code, _, err = self.run_main(
            ["--skill", str(self.root / "missing-skill"), "--dry-run"]
        )
        self.assertEqual(code, 2)
        self.assertIn("evals.json", err)

    def test_missing_evals_json_exits_2(self) -> None:
        skill_dir = self.root / "my-skill"
        skill_dir.mkdir()
        code, _, err = self.run_main(["--skill", str(skill_dir), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("evals.json", err)

    def test_skill_name_must_be_string(self) -> None:
        skill_dir = self.root / "my-skill"
        write_evals_json(skill_dir, {"skill_name": 123, "evals": []})
        code, _, err = self.run_main(["--skill", str(skill_dir), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("skill_name", err)

    def test_evals_must_be_non_empty_list(self) -> None:
        skill_dir = self.root / "my-skill"
        write_evals_json(skill_dir, {"skill_name": "s", "evals": []})
        code, _, err = self.run_main(["--skill", str(skill_dir), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("evals", err)

    def test_eval_id_must_be_integer(self) -> None:
        skill_dir = self.root / "my-skill"
        write_evals_json(
            skill_dir,
            {
                "skill_name": "s",
                "evals": [
                    {"id": "one", "prompt": "p", "expected_output": "e"}
                ],
            },
        )
        code, _, err = self.run_main(["--skill", str(skill_dir), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("id", err)

    def test_eval_ids_must_be_unique(self) -> None:
        skill_dir = self.root / "my-skill"
        write_evals_json(
            skill_dir,
            {
                "skill_name": "s",
                "evals": [
                    {"id": 1, "prompt": "p1", "expected_output": "e1"},
                    {"id": 1, "prompt": "p2", "expected_output": "e2"},
                ],
            },
        )
        code, _, err = self.run_main(["--skill", str(skill_dir), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("unique", err)

    def test_eval_prompt_must_be_non_empty(self) -> None:
        skill_dir = self.root / "my-skill"
        write_evals_json(
            skill_dir,
            {
                "skill_name": "s",
                "evals": [{"id": 1, "prompt": "", "expected_output": "e"}],
            },
        )
        code, _, err = self.run_main(["--skill", str(skill_dir), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("prompt", err)

    def test_eval_expected_output_must_be_non_empty(self) -> None:
        skill_dir = self.root / "my-skill"
        write_evals_json(
            skill_dir,
            {
                "skill_name": "s",
                "evals": [{"id": 1, "prompt": "p", "expected_output": ""}],
            },
        )
        code, _, err = self.run_main(["--skill", str(skill_dir), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("expected_output", err)

    def test_dry_run_creates_workspace_layout(self) -> None:
        skill_dir = self.root / "csv-analyzer"
        write_evals_json(skill_dir, valid_evals_payload(2))
        workspace_root = self.root / "workspaces"

        code, out, err = self.run_main(
            [
                "--skill",
                str(skill_dir),
                "--dry-run",
                "--workspace-root",
                str(workspace_root),
            ]
        )

        self.assertEqual(code, 0, err)
        iteration_dir = workspace_root / "csv-analyzer-workspace" / "iteration-1"
        for eval_id in (1, 2):
            for pass_name in ("with_skill", "without_skill"):
                pass_dir = iteration_dir / f"eval-{eval_id}" / pass_name
                self.assertTrue(pass_dir.is_dir(), pass_dir)

                timing = json.loads((pass_dir / "timing.json").read_text())
                self.assertEqual(timing["duration_ms"], 0)
                self.assertEqual(timing["total_tokens"], 0)
                self.assertTrue(timing["dry_run"])

                grading = json.loads((pass_dir / "grading.json").read_text())
                self.assertEqual(grading["summary"]["total"], 0)

        benchmark = json.loads((iteration_dir / "benchmark.json").read_text())
        self.assertIn("run_summary", benchmark)
        self.assertIn("with_skill", benchmark["run_summary"])
        self.assertIn("without_skill", benchmark["run_summary"])

        # One plan line per eval per pass (2 evals * 2 passes = 4 lines).
        plan_lines = [line for line in out.splitlines() if "with_skill" in line or "without_skill" in line]
        self.assertEqual(len(plan_lines), 4)
        for name in ("with_skill", "without_skill"):
            self.assertIn(name, out)

    def test_dry_run_default_workspace_is_next_to_skill(self) -> None:
        skill_dir = self.root / "csv-analyzer"
        write_evals_json(skill_dir, valid_evals_payload(1))

        code, _, err = self.run_main(["--skill", str(skill_dir), "--dry-run"])

        self.assertEqual(code, 0, err)
        expected = self.root / "csv-analyzer-workspace" / "iteration-1" / "eval-1" / "with_skill"
        self.assertTrue(expected.is_dir())

    def test_eval_id_filter_runs_only_matching_eval(self) -> None:
        skill_dir = self.root / "csv-analyzer"
        write_evals_json(skill_dir, valid_evals_payload(3))
        workspace_root = self.root / "workspaces"

        code, _, err = self.run_main(
            [
                "--skill",
                str(skill_dir),
                "--dry-run",
                "--workspace-root",
                str(workspace_root),
                "--eval-id",
                "2",
            ]
        )

        self.assertEqual(code, 0, err)
        iteration_dir = workspace_root / "csv-analyzer-workspace" / "iteration-1"
        self.assertFalse((iteration_dir / "eval-1").exists())
        self.assertTrue((iteration_dir / "eval-2").exists())
        self.assertFalse((iteration_dir / "eval-3").exists())

    def test_eval_id_filter_repeatable(self) -> None:
        skill_dir = self.root / "csv-analyzer"
        write_evals_json(skill_dir, valid_evals_payload(3))
        workspace_root = self.root / "workspaces"

        code, _, err = self.run_main(
            [
                "--skill",
                str(skill_dir),
                "--dry-run",
                "--workspace-root",
                str(workspace_root),
                "--eval-id",
                "1",
                "--eval-id",
                "3",
            ]
        )

        self.assertEqual(code, 0, err)
        iteration_dir = workspace_root / "csv-analyzer-workspace" / "iteration-1"
        self.assertTrue((iteration_dir / "eval-1").exists())
        self.assertFalse((iteration_dir / "eval-2").exists())
        self.assertTrue((iteration_dir / "eval-3").exists())

    def test_iteration_option_controls_directory_name(self) -> None:
        skill_dir = self.root / "csv-analyzer"
        write_evals_json(skill_dir, valid_evals_payload(1))
        workspace_root = self.root / "workspaces"

        code, _, err = self.run_main(
            [
                "--skill",
                str(skill_dir),
                "--dry-run",
                "--workspace-root",
                str(workspace_root),
                "--iteration",
                "5",
            ]
        )

        self.assertEqual(code, 0, err)
        iteration_dir = workspace_root / "csv-analyzer-workspace" / "iteration-5"
        self.assertTrue((iteration_dir / "eval-1" / "with_skill").is_dir())

    def test_runner_option_accepts_pi_and_claude(self) -> None:
        skill_dir = self.root / "csv-analyzer"
        write_evals_json(skill_dir, valid_evals_payload(1))
        workspace_root = self.root / "workspaces"

        for runner in ("pi", "claude"):
            code, _, err = self.run_main(
                [
                    "--skill",
                    str(skill_dir),
                    "--dry-run",
                    "--workspace-root",
                    str(workspace_root),
                    "--runner",
                    runner,
                ]
            )
            self.assertEqual(code, 0, err)

    def test_runner_option_rejects_unknown_value(self) -> None:
        skill_dir = self.root / "csv-analyzer"
        write_evals_json(skill_dir, valid_evals_payload(1))

        with self.assertRaises(SystemExit) as ctx:
            with redirect_stderr(io.StringIO()):
                run_evals.main(
                    [
                        "--skill",
                        str(skill_dir),
                        "--dry-run",
                        "--runner",
                        "nonsense",
                    ]
                )
        self.assertNotEqual(ctx.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
