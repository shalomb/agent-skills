#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Run a skill's evals/evals.json with and without the skill, into a workspace.

  run-evals.py --skill skills/NAME --dry-run
  run-evals.py --skill skills/NAME --live --runner 'pi -p'

The layout follows docs/how-to/evaluating-skills.md. A live run spends model
tokens, so it needs both --live and an explicit --runner: a shell command that
reads the prompt on stdin and prints the answer. EVAL_SKILL_PATH is set for the
with_skill run and unset for the baseline.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

CONFIGS = ("with_skill", "without_skill")


def load_evals(skill: Path) -> list[dict]:
    path = skill / "evals" / "evals.json"
    if not path.is_file():
        sys.exit(f"run-evals: no evals/evals.json under {skill}")
    return json.loads(path.read_text(encoding="utf-8"))["evals"]


def next_iteration(workspace: Path) -> Path:
    n = 1
    while (workspace / f"iteration-{n}").exists():
        n += 1
    return workspace / f"iteration-{n}"


def run_one(runner: str, prompt: str, skill: Path | None, out: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "EVAL_SKILL_PATH"}
    if skill:
        env["EVAL_SKILL_PATH"] = str(skill)
    (out / "outputs").mkdir(parents=True)
    start = time.monotonic()
    done = subprocess.run(
        runner, shell=True, input=prompt, capture_output=True, text=True, env=env
    )
    timing = {
        "duration_ms": int((time.monotonic() - start) * 1000),
        "exit_code": done.returncode,
        # token counts come from the runner's own receipt; not knowable here
        "total_tokens": None,
    }
    (out / "outputs" / "response.txt").write_text(done.stdout, encoding="utf-8")
    (out / "timing.json").write_text(json.dumps(timing, indent=2), encoding="utf-8")
    return timing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--skill", required=True, type=Path)
    ap.add_argument("--workspace", type=Path, help="default: <skill>-workspace")
    ap.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    ap.add_argument("--live", action="store_true", help="really run; spends model tokens")
    ap.add_argument("--runner", help="shell command: prompt on stdin, answer on stdout")
    args = ap.parse_args()

    skill = args.skill.resolve()
    evals = load_evals(skill)
    workspace = (args.workspace or skill.parent / f"{skill.name}-workspace").resolve()

    if args.live and not args.runner:
        sys.exit("run-evals: --live needs an explicit --runner (it spends model tokens)")
    if not args.live:
        for e in evals:
            for cfg in CONFIGS:
                print(f"plan eval-{e['id']}/{cfg}: {e['prompt'][:60]}")
        print(f"{len(evals) * len(CONFIGS)} runs; nothing executed (pass --live --runner to run)")
        return 0

    it = next_iteration(workspace)
    results = {}
    for e in evals:
        for cfg in CONFIGS:
            out = it / f"eval-{e['id']}" / cfg
            results[f"eval-{e['id']}/{cfg}"] = run_one(
                args.runner, e["prompt"], skill if cfg == "with_skill" else None, out
            )
    bench = {"skill": skill.name, "runs": len(results), "results": results}
    (it / "benchmark.json").write_text(json.dumps(bench, indent=2), encoding="utf-8")
    print(f"wrote {it}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
