#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Zip a skill folder into NAME.skill, for upload to claude.ai. Refuses a skill with validator errors.

Usage: package_skill.py SKILL_DIR [OUT_DIR]

  OUT_DIR  where NAME.skill goes (default: the current folder)

Exit codes: 0 packaged, 1 validator errors or write failure, 2 usage error.
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quick_validate import UsageError, validate  # noqa: E402

SKIP_PARTS = {"__pycache__", ".pytest_cache", ".git"}


def package(skill: Path, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{skill.name}.skill"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(skill.rglob("*")):
            if f.is_file() and not SKIP_PARTS & set(f.relative_to(skill).parts):
                z.write(f, f.relative_to(skill.parent))
    return target


def main(argv: list[str]) -> int:
    if not 1 <= len(argv) <= 2 or argv[0] in ("-h", "--help"):
        print(__doc__, file=sys.stderr)
        return 2
    skill = Path(argv[0]).resolve()
    out_dir = Path(argv[1]).resolve() if len(argv) == 2 else Path.cwd()
    try:
        findings = validate(skill)
    except UsageError as exc:
        print(exc, file=sys.stderr)
        return 2
    errors = [f for f in findings if f.severity == "error"]
    for f in errors:
        print(f"{skill.name}: error {f.rule}: {f.message}")
    if errors:
        print(f"not packaged: fix {len(errors)} errors (run quick_validate.py {skill})", file=sys.stderr)
        return 1
    try:
        print(f"packaged {package(skill, out_dir)}")
    except OSError as exc:
        print(f"cannot write {out_dir}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
