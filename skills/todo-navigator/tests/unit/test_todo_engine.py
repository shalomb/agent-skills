"""Unit and CLI tests for scripts/todo_engine.py."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from todo_navigator import cli, dag, editor, models, parser

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "todo_engine.py"


def load_todo_engine():
    spec = importlib.util.spec_from_file_location("todo_engine", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestTodoEngineScript(unittest.TestCase):
    def test_reexports_all_declared_symbols(self) -> None:
        mod = load_todo_engine()
        self.assertTrue(mod.__all__)
        for name in mod.__all__:
            self.assertTrue(hasattr(mod, name), f"todo_engine missing {name}")

        self.assertIs(mod.Task, models.Task)
        self.assertIs(mod.main, cli.main)
        self.assertIs(mod.parse_todo_file, parser.parse_todo_file)
        self.assertIs(mod.compute_waves, dag.compute_waves)
        self.assertIs(mod.handle_express_edit, editor.handle_express_edit)

    def test_cli_help_exits_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("usage:", proc.stdout.lower())

    def test_cli_add_list_json_and_status_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir, tempfile.TemporaryDirectory() as cache_dir:
            repo = Path(tmpdir)
            (repo / "TODO.md").write_text("# Backlog\n\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)

            env = dict(os.environ, XDG_CACHE_HOME=cache_dir)

            add_proc = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "add", "Write engine tests", "--prio", "P1"],
                cwd=repo,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(add_proc.returncode, 0, add_proc.stderr)
            self.assertIn("write-engine-tests", add_proc.stdout)

            list_proc = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "list", "--json"],
                cwd=repo,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(list_proc.returncode, 0, list_proc.stderr)
            items = json.loads(list_proc.stdout)
            self.assertEqual(
                items,
                [{"id": "write-engine-tests", "title": "Write engine tests", "goal": "", "claimed_by": ""}],
            )

            status_proc = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "status"],
                cwd=repo,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(status_proc.returncode, 0, status_proc.stderr)
            self.assertIn("0/1 completed (0%)", status_proc.stdout)


if __name__ == "__main__":
    unittest.main()
