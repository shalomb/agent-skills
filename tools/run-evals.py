#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Run skill evals with-skill vs without-skill and benchmark the results.

Reads ``<skill>/evals/evals.json``, validates it, and either prints a dry-run
plan (and scaffolds the workspace layout described in
docs/how-to/evaluating-skills.md) or invokes a headless runner (``pi -p`` or
``claude -p``) for each eval, in both the ``with_skill`` and ``without_skill``
passes, and records timing/grading/benchmark JSON files.

Workspace layout (see docs/how-to/evaluating-skills.md):

    <workspace-root>/<skill-name>-workspace/iteration-<N>/eval-<id>/{with_skill,without_skill}/
        outputs/
        timing.json
        grading.json
    <workspace-root>/<skill-name>-workspace/iteration-<N>/benchmark.json

``--workspace-root`` defaults to the skill directory's parent, so the
workspace sits next to the skill directory.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

PASS_NAMES = ("with_skill", "without_skill")


class EvalsValidationError(ValueError):
    """Raised when evals/evals.json fails validation."""


def load_evals(skill_dir: Path) -> tuple[str, list[dict[str, Any]]]:
    """Load and validate <skill_dir>/evals/evals.json.

    Returns (skill_name, evals). Raises EvalsValidationError on any problem,
    with a message clear enough to show the user directly.
    """
    evals_path = skill_dir / "evals" / "evals.json"
    if not evals_path.is_file():
        raise EvalsValidationError(f"evals.json not found at {evals_path}")

    try:
        raw_text = evals_path.read_text()
    except OSError as exc:
        raise EvalsValidationError(f"could not read {evals_path}: {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise EvalsValidationError(f"{evals_path} is not valid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise EvalsValidationError(f"{evals_path} must contain a JSON object")

    skill_name = data.get("skill_name")
    if not isinstance(skill_name, str) or not skill_name.strip():
        raise EvalsValidationError(
            f"{evals_path}: 'skill_name' must be a non-empty string"
        )

    evals = data.get("evals")
    if not isinstance(evals, list) or len(evals) == 0:
        raise EvalsValidationError(
            f"{evals_path}: 'evals' must be a non-empty list"
        )

    seen_ids: set[int] = set()
    for index, entry in enumerate(evals):
        if not isinstance(entry, dict):
            raise EvalsValidationError(
                f"{evals_path}: evals[{index}] must be an object"
            )

        eval_id = entry.get("id")
        if not isinstance(eval_id, int) or isinstance(eval_id, bool):
            raise EvalsValidationError(
                f"{evals_path}: evals[{index}].id must be an integer"
            )
        if eval_id in seen_ids:
            raise EvalsValidationError(
                f"{evals_path}: duplicate eval id {eval_id}; ids must be unique"
            )
        seen_ids.add(eval_id)

        prompt = entry.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise EvalsValidationError(
                f"{evals_path}: evals[{index}] (id={eval_id}) 'prompt' must be"
                " a non-empty string"
            )

        expected_output = entry.get("expected_output")
        if not isinstance(expected_output, str) or not expected_output.strip():
            raise EvalsValidationError(
                f"{evals_path}: evals[{index}] (id={eval_id}) 'expected_output'"
                " must be a non-empty string"
            )

    return skill_name, evals


def empty_timing(dry_run: bool) -> dict[str, Any]:
    return {"total_tokens": 0, "duration_ms": 0, "dry_run": dry_run}


def empty_grading(dry_run: bool) -> dict[str, Any]:
    return {
        "dry_run": dry_run,
        "assertion_results": [],
        "summary": {"passed": 0, "failed": 0, "total": 0, "pass_rate": 0.0},
    }


def empty_benchmark(dry_run: bool, eval_count: int) -> dict[str, Any]:
    pass_summary = {
        "evals": eval_count,
        "pass_rate": {"mean": 0.0, "stddev": 0.0},
        "time_seconds": {"mean": 0.0, "stddev": 0.0},
        "tokens": {"mean": 0.0, "stddev": 0.0},
    }
    return {
        "dry_run": dry_run,
        "run_summary": {
            "with_skill": dict(pass_summary),
            "without_skill": dict(pass_summary),
            "delta": {"pass_rate": 0.0, "time_seconds": 0.0, "tokens": 0.0},
        },
    }


def invoke_runner_headless(
    runner: str, skill_dir: Path | None, prompt: str
) -> tuple[subprocess.CompletedProcess[str], int]:
    """Invoke the runner headlessly and return (completed process, duration_ms).

    Never called in --dry-run mode, and never exercised by tests (no model
    calls, no tokens, per the test-first brief).
    """
    cmd = [runner, "-p", prompt]
    if skill_dir is not None:
        cmd.extend(["--skill", str(skill_dir)])

    start = time.monotonic()
    completed = subprocess.run(cmd, capture_output=True, text=True)
    duration_ms = int((time.monotonic() - start) * 1000)
    return completed, duration_ms


def run_eval_pass(
    *,
    runner: str,
    skill_dir: Path,
    eval_entry: dict[str, Any],
    pass_name: str,
    pass_dir: Path,
) -> None:
    """Run one (eval, pass) combination for real and record its results."""
    (pass_dir / "outputs").mkdir(parents=True, exist_ok=True)
    skill_for_pass = skill_dir if pass_name == "with_skill" else None

    completed, duration_ms = invoke_runner_headless(
        runner, skill_for_pass, eval_entry["prompt"]
    )

    timing = {"total_tokens": 0, "duration_ms": duration_ms, "dry_run": False}
    (pass_dir / "timing.json").write_text(json.dumps(timing, indent=2) + "\n")

    grading = empty_grading(dry_run=False)
    (pass_dir / "grading.json").write_text(json.dumps(grading, indent=2) + "\n")

    if completed.returncode != 0:
        print(
            f"warning: {runner} exited {completed.returncode} for eval "
            f"{eval_entry['id']} ({pass_name})",
            file=sys.stderr,
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run-evals.py",
        description=(
            "Run skill evals (with_skill vs without_skill) from "
            "<skill>/evals/evals.json and record timing/grading/benchmark "
            "JSON per docs/how-to/evaluating-skills.md."
        ),
    )
    parser.add_argument(
        "--skill",
        required=True,
        type=Path,
        help="Path to the skill directory (must contain evals/evals.json)",
    )
    parser.add_argument(
        "--runner",
        choices=["pi", "claude"],
        default="pi",
        help="Headless CLI runner to invoke for each eval pass (default: pi)",
    )
    parser.add_argument(
        "--iteration",
        type=int,
        default=1,
        help="Iteration number; results are written to iteration-N/ (default: 1)",
    )
    parser.add_argument(
        "--eval-id",
        dest="eval_ids",
        type=int,
        action="append",
        default=None,
        help="Only run the eval with this id. Repeatable to select several ids.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Print the run plan and scaffold the workspace/JSON files without "
            "invoking the runner"
        ),
    )
    parser.add_argument(
        "--workspace-root",
        type=Path,
        default=None,
        help=(
            "Directory to create <skill>-workspace/ inside "
            "(default: the skill directory's parent)"
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    skill_dir: Path = args.skill
    try:
        skill_name, evals = load_evals(skill_dir)
    except EvalsValidationError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.eval_ids is not None:
        selected_ids = set(args.eval_ids)
        evals = [e for e in evals if e["id"] in selected_ids]

    workspace_root = args.workspace_root or skill_dir.parent
    workspace_dir = workspace_root / f"{skill_dir.name}-workspace"
    iteration_dir = workspace_dir / f"iteration-{args.iteration}"

    for eval_entry in evals:
        eval_dir = iteration_dir / f"eval-{eval_entry['id']}"
        for pass_name in PASS_NAMES:
            pass_dir = eval_dir / pass_name
            if args.dry_run:
                print(
                    f"[dry-run] skill={skill_name} eval={eval_entry['id']} "
                    f"pass={pass_name} runner={args.runner} -> {pass_dir}"
                )
                pass_dir.mkdir(parents=True, exist_ok=True)
                (pass_dir / "outputs").mkdir(parents=True, exist_ok=True)
                (pass_dir / "timing.json").write_text(
                    json.dumps(empty_timing(dry_run=True), indent=2) + "\n"
                )
                (pass_dir / "grading.json").write_text(
                    json.dumps(empty_grading(dry_run=True), indent=2) + "\n"
                )
            else:
                run_eval_pass(
                    runner=args.runner,
                    skill_dir=skill_dir,
                    eval_entry=eval_entry,
                    pass_name=pass_name,
                    pass_dir=pass_dir,
                )

    iteration_dir.mkdir(parents=True, exist_ok=True)
    benchmark = empty_benchmark(dry_run=args.dry_run, eval_count=len(evals))
    (iteration_dir / "benchmark.json").write_text(
        json.dumps(benchmark, indent=2) + "\n"
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
