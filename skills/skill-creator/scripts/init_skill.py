#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Create a skill folder that already passes quick_validate.py.

Usage: init_skill.py NAME [--path DIR] [--with-scripts]

  NAME            lowercase letters, digits and single hyphens, at most 64 characters
  --path DIR      parent folder (default: the current folder)
  --with-scripts  add scripts/example.py with a pytest-bdd acceptance test for it

Exit codes: 0 created, 1 the folder exists or cannot be written, 2 usage error.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MAX_NAME = 64  # spec limit

SKILL_MD = """\
---
name: {name}
description: TODO what the skill does, with the words a user will type. Use when TODO concrete triggers. Not for TODO, which the TODO skill does.
---

# {title}

Outcome: TODO one sentence on what is true when the job is done.

## Workflow

1. TODO the first step. Give an exact command for fragile steps; say what to look for in open ones.
2. Validate: TODO the check, and what to do when it fails.

## Gotchas

- TODO a fact that defies a reasonable assumption. Add one each time you correct the agent.

## Related skills

TODO the skills next to this one and when to hand off.
"""

SCRIPTS_SECTION = """
## Scripts

Run, do not read: `scripts/example.py NAME` prints a greeting. Exit 0 on success, 2 on usage error.
"""

EXAMPLE_PY = '''\
#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Print a greeting. Replace with the real script; keep the tests in step.

Usage: example.py NAME
Exit codes: 0 printed, 2 usage error.
"""
import sys


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    print(f"hello {argv[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''

EXAMPLE_FEATURE = """\
Feature: example.py greets by name
  Scenario: A name is greeted
    When I run example.py with "world"
    Then the exit code is 0
    And the output is "hello world"

  Scenario: No name is a usage error
    When I run example.py with no arguments
    Then the exit code is 2
"""

EXAMPLE_STEPS = '''\
"""Steps for features/example.feature. Run: uv run --with pytest --with pytest-bdd pytest tests"""
import subprocess
import sys
from pathlib import Path

import pytest
from pytest_bdd import parsers, scenarios, then, when

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "example.py"

scenarios("features/example.feature")


@pytest.fixture
def ctx():
    return {}


@when(parsers.parse('I run example.py with "{arg}"'))
def run_with(ctx, arg):
    ctx["r"] = subprocess.run([sys.executable, str(SCRIPT), arg], capture_output=True, text=True)


@when("I run example.py with no arguments")
def run_without(ctx):
    ctx["r"] = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)


@then(parsers.parse("the exit code is {code:d}"))
def exit_code(ctx, code):
    assert ctx["r"].returncode == code, ctx["r"].stderr


@then(parsers.parse('the output is "{text}"'))
def output(ctx, text):
    assert ctx["r"].stdout.strip() == text
'''


def scaffold(name: str, parent: Path, with_scripts: bool) -> Path:
    skill = parent / name
    skill.mkdir(parents=True)  # FileExistsError if it exists: never overwrite
    title = " ".join(w.capitalize() for w in name.split("-"))
    (skill / "SKILL.md").write_text(SKILL_MD.format(name=name, title=title)
                                    + (SCRIPTS_SECTION if with_scripts else ""))
    if with_scripts:
        (skill / "scripts").mkdir()
        (skill / "tests" / "features").mkdir(parents=True)
        script = skill / "scripts" / "example.py"
        script.write_text(EXAMPLE_PY)
        script.chmod(0o755)
        (skill / "tests" / "features" / "example.feature").write_text(EXAMPLE_FEATURE)
        (skill / "tests" / "test_example.py").write_text(EXAMPLE_STEPS)
    return skill


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("name")
    p.add_argument("--path", type=Path, default=Path("."))
    p.add_argument("--with-scripts", action="store_true")
    a = p.parse_args(argv)
    if not NAME.fullmatch(a.name) or len(a.name) > MAX_NAME:
        print(f"bad name '{a.name}': lowercase letters, digits and single hyphens, at most {MAX_NAME}",
              file=sys.stderr)
        return 2
    try:
        skill = scaffold(a.name, a.path, a.with_scripts)
    except FileExistsError:
        print(f"{a.path / a.name} exists; not overwritten", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"cannot create {a.path / a.name}: {exc}", file=sys.stderr)
        return 1
    print(f"created {skill}")
    print("next: replace each TODO, then run quick_validate.py", skill)
    return 0


if __name__ == "__main__":
    sys.exit(main())
