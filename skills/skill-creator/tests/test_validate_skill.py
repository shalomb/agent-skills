"""Step definitions for validate_skill.feature. They run quick_validate.py as a user would."""
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "quick_validate.py"

scenarios("features/validate_skill.feature")

VALID_BODY = "# Demo\n\nDo the demo.\n\n## Gotchas\n\n- None yet.\n"


class Skill:
    def __init__(self, root: Path, name: str):
        self.dir = root / name
        self.dir.mkdir()
        self.fm = {"name": name,
                   "description": "Runs a demo task. Use when testing the validator. Not for real work."}
        self.body = VALID_BODY

    def write(self):
        text = "---\n" + yaml.safe_dump(self.fm, sort_keys=False, width=10_000) + "---\n" + self.body
        (self.dir / "SKILL.md").write_text(text)

    def add(self, rel, text):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


@pytest.fixture
def ctx(tmp_path):
    return {"root": tmp_path, "skills": []}


def _skill(ctx):
    return ctx["skills"][0]


def _run(ctx, *args, dirs=None, cwd=None):
    for s in ctx["skills"]:
        s.write()
    dirs = dirs or [str(s.dir) for s in ctx["skills"]]
    ctx["result"] = subprocess.run([sys.executable, str(SCRIPT), *dirs, *args],
                                   capture_output=True, text=True, timeout=120, cwd=cwd)


# --- Given ----------------------------------------------------------------------

@given(parsers.parse('a skill folder "{name}" with a valid SKILL.md'))
def skill_folder(ctx, name):
    ctx["skills"].append(Skill(ctx["root"], name))


@given(parsers.parse('a second skill folder "{name}" with a valid SKILL.md'))
def second_skill(ctx, name):
    ctx["skills"].append(Skill(ctx["root"], name))


@given(parsers.parse('the frontmatter field "{field}" is "{value}"'))
def set_field(ctx, field, value):
    _skill(ctx).fm[field] = value


@given(parsers.parse("the description is {n:d} characters long"))
def long_description(ctx, n):
    base = "Use when testing. Not for real work. "
    _skill(ctx).fm["description"] = (base + "x" * n)[:n]


@given(parsers.parse("the SKILL.md body has {n:d} lines"))
def long_body(ctx, n):
    _skill(ctx).body = VALID_BODY + "line\n" * (n - VALID_BODY.count("\n"))


@given(parsers.parse('SKILL.md links to "{target}"'))
def link_to(ctx, target):
    _skill(ctx).body += f"\nRead [it]({target}) when needed.\n"


@given(parsers.parse('the folder is named "{name}"'))
def rename_folder(ctx, name):
    s = _skill(ctx)
    new = s.dir.with_name(name)
    s.dir.rename(new)
    s.dir = new


@given(parsers.parse('SKILL.md has a code fence that links to "{target}"'))
def fenced_link(ctx, target):
    _skill(ctx).body += f"\n```markdown\nSee [x]({target}).\n```\n"


@given(parsers.parse('SKILL.md has inline code "{code}"'))
def inline_code(ctx, code):
    _skill(ctx).body += f"\nBad: `{code}, use the old API`.\n"


@given(parsers.parse('the description has no "Use when" clause'))
def no_when(ctx):
    _skill(ctx).fm["description"] = "Runs a demo task. Not for real work."


@given(parsers.parse('a reference "{rel}" that links to "{target}"'))
def reference_linking(ctx, rel, target):
    _skill(ctx).add(rel, f"# A\n\nSee [b]({target}).\n")
    _skill(ctx).body += f"\nRead [{rel}]({rel}) when needed.\n"


@given(parsers.parse('a reference "{rel}" with {n:d} lines'))
def reference_lines(ctx, rel, n):
    _skill(ctx).add(rel, "# Ref\n" + "text\n" * (n - 1))
    _skill(ctx).body += f"\nRead [{rel}]({rel}) when needed.\n"


@given(parsers.parse('a script "{rel}"'))
def script(ctx, rel):
    _skill(ctx).add(rel, "print('hi')\n" if rel.endswith(".py") else "echo hi\n")


@given(parsers.parse('a test "{rel}" that names "{script_name}"'))
def passing_test(ctx, rel, script_name):
    if rel.endswith(".feature"):
        _skill(ctx).add(rel, f"Feature: {script_name}\n  Scenario: runs\n    Given nothing\n")
    else:
        _skill(ctx).add(rel, f'def test_names():\n    assert "{script_name}"\n')


@given(parsers.parse('a failing test "{rel}" that names "{script_name}"'))
def failing_test(ctx, rel, script_name):
    _skill(ctx).add(rel, f'def test_names():\n    assert not "{script_name}"\n')


# --- When -----------------------------------------------------------------------

@when("I validate the skill")
def validate(ctx):
    _run(ctx)


@when(parsers.parse('I validate the skill with "{flag}"'))
def validate_with(ctx, flag):
    _run(ctx, flag)


@when(parsers.parse('I validate the skill by its relative path with "{flag}"'))
def validate_relative(ctx, flag):
    _run(ctx, flag, dirs=[_skill(ctx).dir.name], cwd=ctx["root"])


@when("I validate both skills")
def validate_both(ctx):
    _run(ctx)


@when("I validate a folder with no SKILL.md")
def validate_empty(ctx):
    empty = ctx["root"] / "empty"
    empty.mkdir()
    ctx["skills"] = []
    _run(ctx, dirs=[str(empty)])


# --- Then -----------------------------------------------------------------------

def _out(ctx):
    return ctx["result"].stdout + ctx["result"].stderr


@then(parsers.parse("the exit code is {code:d}"))
def exit_code(ctx, code):
    assert ctx["result"].returncode == code, _out(ctx)


@then("the output has no errors")
def no_errors(ctx):
    assert " error " not in _out(ctx), _out(ctx)


@then(parsers.parse('the output has error "{rule}"'))
def has_error(ctx, rule):
    assert f" error {rule}:" in _out(ctx), _out(ctx)


@then(parsers.parse('the output has no error "{rule}"'))
def has_no_error(ctx, rule):
    assert f" error {rule}:" not in _out(ctx), _out(ctx)


@then(parsers.parse('the output has advice "{rule}"'))
def has_advice(ctx, rule):
    assert f" advice {rule}:" in _out(ctx), _out(ctx)


@then(parsers.parse('the output has no advice "{rule}"'))
def has_no_advice(ctx, rule):
    assert f" advice {rule}:" not in _out(ctx), _out(ctx)


@then(parsers.parse('the output has error "{rule}" for "{subject}"'))
def has_error_for(ctx, rule, subject):
    lines = [l for l in _out(ctx).splitlines() if f" error {rule}:" in l]
    assert any(subject in l for l in lines), _out(ctx)


@then(parsers.parse('the output has no error "{rule}" for "{subject}"'))
def has_no_error_for(ctx, rule, subject):
    lines = [l for l in _out(ctx).splitlines() if f" error {rule}:" in l]
    assert not any(subject in l for l in lines), _out(ctx)


@then(parsers.parse('the output names "{a}" and "{b}"'))
def names_both(ctx, a, b):
    assert a in _out(ctx) and b in _out(ctx), _out(ctx)
