"""Step definitions for scaffold_and_package.feature: init_skill.py and package_skill.py, run as a user would."""
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"

scenarios("features/scaffold_and_package.feature")


@pytest.fixture
def ctx(tmp_path):
    return {"work": tmp_path}


def _run(ctx, script, *args):
    ctx["result"] = subprocess.run([sys.executable, str(SCRIPTS / script), *args],
                                   capture_output=True, text=True, cwd=ctx["work"], timeout=300)
    return ctx["result"]


@given(parsers.parse('a folder "{name}" exists with a file "{file}"'))
def existing(ctx, name, file):
    (ctx["work"] / name).mkdir()
    (ctx["work"] / name / file).write_text("keep")


@given(parsers.parse('I ran init_skill.py "{name}" in the work folder'))
@when(parsers.parse('I run init_skill.py "{name}" in the work folder'))
def init(ctx, name):
    _run(ctx, "init_skill.py", name, "--path", str(ctx["work"]))


@when(parsers.parse('I run init_skill.py "{name}" with "{flag}" in the work folder'))
def init_flag(ctx, name, flag):
    _run(ctx, "init_skill.py", name, "--path", str(ctx["work"]), flag)
    assert ctx["result"].returncode == 0, ctx["result"].stdout + ctx["result"].stderr


@given(parsers.parse('the skill "{name}" has a script with no test'))
def untested(ctx, name):
    (ctx["work"] / name / "scripts").mkdir(exist_ok=True)
    (ctx["work"] / name / "scripts" / "lonely.py").write_text("print(1)\n")


@when(parsers.parse('I run package_skill.py on "{name}"'))
def package(ctx, name):
    _run(ctx, "package_skill.py", str(ctx["work"] / name), str(ctx["work"]))


@then(parsers.parse("the exit code is {code:d}"))
def exit_code(ctx, code):
    r = ctx["result"]
    assert r.returncode == code, r.stdout + r.stderr


@then(parsers.parse('the folder "{name}" has a SKILL.md with name "{want}"'))
def has_name(ctx, name, want):
    assert f"name: {want}\n" in (ctx["work"] / name / "SKILL.md").read_text()


@then(parsers.parse('SKILL.md has a "Gotchas" section and a "Use when" description'))
def has_sections(ctx):
    text = (ctx["work"] / "pdf-forms" / "SKILL.md").read_text()
    assert "## Gotchas" in text and "Use when" in text


@then(parsers.parse('quick_validate.py reports no errors for "{name}"'))
def validates(ctx, name):
    r = _run(ctx, "quick_validate.py", str(ctx["work"] / name))
    assert r.returncode == 0 and " error " not in r.stdout, r.stdout + r.stderr


@then(parsers.parse('quick_validate.py with "{flag}" reports no errors for "{name}"'))
def validates_flag(ctx, flag, name):
    r = _run(ctx, "quick_validate.py", str(ctx["work"] / name), flag)
    assert r.returncode == 0 and " error " not in r.stdout, r.stdout + r.stderr


@then(parsers.parse('the folder "{name}" has "{rel}"'))
def has_file(ctx, name, rel):
    assert (ctx["work"] / name / rel).is_file()


@then(parsers.parse('every script in "{name}" has an "Exit codes:" line in its docstring'))
def exit_codes_documented(ctx, name):
    import ast
    for f in (ctx["work"] / name / "scripts").glob("*.py"):
        assert "Exit codes:" in (ast.get_docstring(ast.parse(f.read_text())) or ""), f


def test_skill_creator_scripts_document_exit_codes():
    import ast
    for f in SCRIPTS.glob("*.py"):
        assert "Exit codes:" in (ast.get_docstring(ast.parse(f.read_text())) or ""), f.name


@then(parsers.parse('no folder "{name}" exists'))
def no_folder(ctx, name):
    assert not (ctx["work"] / name).exists()


@then(parsers.parse('"{zipname}" holds "{member}"'))
def zip_holds(ctx, zipname, member):
    with zipfile.ZipFile(ctx["work"] / zipname) as z:
        assert member in z.namelist()


@then(parsers.parse('no file "{name}" exists'))
def no_file(ctx, name):
    assert not (ctx["work"] / name).exists()
