#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Validate skills against the Agent Skills spec and the authoring principles.

Usage: quick_validate.py SKILL_DIR [SKILL_DIR ...] [--strict] [--run-tests]

  --strict     advice also fails the run
  --run-tests  run the skill's own tests with pytest (and pytest-bdd)

Output: one line per finding, "<skill>: error|advice <rule>: <message>",
then "<skill>: ok" or "<skill>: N errors, M advice".
Rules and their reasons: references/principles.md.
Exit codes: 0 pass, 1 findings fail the run, 2 usage error (for example no SKILL.md).
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
RESERVED = ("anthropic", "claude")
MAX_NAME, MAX_DESC, MAX_COMPAT = 64, 1024, 500   # spec limits
MAX_BODY_LINES = 500                              # spec: keep SKILL.md under 500 lines
LONG_REFERENCE = 100                              # Anthropic: contents list above 100 lines
CODE_SUFFIXES = {".py", ".sh", ".bash", ".js", ".mjs", ".ts", ".rb", ".go", ".pl"}
IGNORED_DIRS = {".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
TEST_TIMEOUT = 600                                # seconds; skill suites run in well under a minute

LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
WHEN = re.compile(r"\b(use (this )?when|triggers? on|use for)\b", re.I)
NOT_FOR = re.compile(r"\b(not for|do not use|don't use)\b", re.I)
CONTENTS = re.compile(r"^#{1,3}\s*(table of )?contents\b", re.I | re.M)
GOTCHAS = re.compile(r"^#{2,3}\s.*gotcha", re.I | re.M)
BACKSLASH_PATH = re.compile(r"\b[\w.-]+\\[\w.-]+\.(md|py|sh|json|ya?ml)\b")
DATED = re.compile(r"\b(before|after|until|from)\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d{4}\b", re.I)


class UsageError(Exception):
    pass


@dataclass
class Finding:
    severity: str  # "error" or "advice"
    rule: str
    message: str


def split_frontmatter(text: str) -> tuple[dict, str, list[Finding]]:
    m = re.match(r"^---\n(.*?)\n---\n?(.*)\Z", text, re.S)
    if not m:
        return {}, text, [Finding("error", "frontmatter", "no YAML frontmatter between --- lines")]
    try:
        fm = yaml.safe_load(m.group(1))
    except yaml.YAMLError as exc:
        return {}, m.group(2), [Finding("error", "frontmatter", f"invalid YAML: {exc}")]
    if not isinstance(fm, dict):
        return {}, m.group(2), [Finding("error", "frontmatter", "frontmatter must be a mapping")]
    return fm, m.group(2), []


def check_frontmatter(fm: dict, folder: str) -> list[Finding]:
    out = []
    extra = set(fm) - ALLOWED_KEYS
    if extra:
        out.append(Finding("error", "frontmatter-keys",
                           f"unknown keys {sorted(extra)}; allowed: {sorted(ALLOWED_KEYS)}"))
    name, desc = fm.get("name"), fm.get("description")
    if not isinstance(name, str) or not name.strip():
        out.append(Finding("error", "name-format", "name is missing or not a string"))
    else:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > MAX_NAME:
            out.append(Finding("error", "name-format",
                               f"'{name}': lowercase letters, digits and single hyphens, at most {MAX_NAME}"))
        if name != folder:
            out.append(Finding("error", "name-matches-folder", f"name '{name}' differs from folder '{folder}'"))
        if any(r in name.split("-") for r in RESERVED):
            out.append(Finding("advice", "name-reserved", f"'{name}' uses a reserved word {RESERVED}"))
    if not isinstance(desc, str) or not desc.strip():
        out.append(Finding("error", "description-format", "description is missing or empty"))
    else:
        if "<" in desc or ">" in desc:
            out.append(Finding("error", "description-format", "description must not contain < or >"))
        if len(desc) > MAX_DESC:
            out.append(Finding("error", "description-length", f"{len(desc)} characters; maximum {MAX_DESC}"))
        if not WHEN.search(desc):
            out.append(Finding("advice", "description-when", "add 'Use when ...' with concrete triggers"))
        if not NOT_FOR.search(desc):
            out.append(Finding("advice", "description-not-for", "add 'Not for ...' naming the nearby skill"))
    compat = fm.get("compatibility")
    if compat is not None and (not isinstance(compat, str) or len(compat) > MAX_COMPAT):
        out.append(Finding("error", "compatibility", f"must be a string of at most {MAX_COMPAT} characters"))
    return out


FENCE = re.compile(r"^(```|~~~).*?^\1", re.S | re.M)
CODE_SPAN = re.compile(r"`[^`\n]*`")


def prose(text: str) -> str:
    """Text with code fences and code spans removed: links and dates in examples are not content."""
    return CODE_SPAN.sub("", FENCE.sub("", text))


def local_links(text: str) -> list[str]:
    links = []
    for target in LINK.findall(prose(text)):
        target = target.split("#", 1)[0]
        if not target or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or "{" in target or target.startswith("/"):
            continue
        links.append(target)
    return links


def check_body(skill: Path, body: str) -> list[Finding]:
    out = []
    n = body.count("\n") + (0 if body.endswith("\n") or not body else 1)
    if n > MAX_BODY_LINES:
        out.append(Finding("error", "body-length", f"SKILL.md body has {n} lines; maximum {MAX_BODY_LINES}"))
    for target in local_links(body):
        if not (skill / target).exists():
            out.append(Finding("error", "broken-link", f"SKILL.md links to missing {target}"))
    if not GOTCHAS.search(body):
        out.append(Finding("advice", "gotchas", "add a '## Gotchas' section"))
    return out


def in_ignored_dir(p: Path, root: Path) -> bool:
    return bool(IGNORED_DIRS.intersection(p.relative_to(root).parts[:-1]))


def check_text_files(skill: Path) -> list[Finding]:
    out = []
    for f in sorted(skill.rglob("*.md")):
        if in_ignored_dir(f, skill):
            continue
        rel = f.relative_to(skill).as_posix()
        if rel.startswith("tests/"):
            continue
        raw = f.read_text(errors="replace")
        text = prose(raw)
        if BACKSLASH_PATH.search(text):
            out.append(Finding("advice", "backslash-path", f"{rel}: use forward slashes in paths"))
        if DATED.search(text):
            out.append(Finding("advice", "dated-text", f"{rel}: '{DATED.search(text).group(0)}' will go stale"))
        if rel.startswith("references/"):
            if raw.count("\n") > LONG_REFERENCE and not CONTENTS.search(raw):
                out.append(Finding("advice", "reference-contents",
                                   f"{rel}: over {LONG_REFERENCE} lines; start with a Contents list"))
            for target in local_links(raw):
                dest = (f.parent / target).resolve()
                if target.endswith(".md") and dest.is_file() and dest.is_relative_to(skill.resolve()):
                    out.append(Finding("advice", "nested-reference",
                                       f"{rel} links to {target}; link it from SKILL.md instead"))
    return out


def is_test_file(p: Path, skill: Path) -> bool:
    n = p.name
    return (n.startswith("test_") and n.endswith(".py")) or n.endswith("_test.py") \
        or n.endswith(".feature") or n.endswith(".bats") or ".test." in n \
        or (n == "conftest.py")


def scripts_of(skill: Path) -> list[Path]:
    root = skill / "scripts"
    if not root.is_dir():
        return []
    found = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or in_ignored_dir(p, root) or "tests" in p.relative_to(root).parts or p.name.startswith(("_", ".")):
            continue
        if is_test_file(p, skill):
            continue
        if p.suffix in CODE_SUFFIXES or (p.suffix == "" and p.stat().st_mode & 0o111):
            found.append(p)
    return found


def check_code(skill: Path) -> list[Finding]:
    scripts = scripts_of(skill)
    if not scripts:
        return []
    tests = [p for p in skill.rglob("*") if p.is_file() and not in_ignored_dir(p, skill) and is_test_file(p, skill)]
    if not [t for t in tests if t.name != "conftest.py"]:
        return [Finding("error", "code-without-tests",
                        f"{len(scripts)} script(s) in scripts/ and no tests; see principle 8")]
    corpus = "\n".join(t.read_text(errors="replace") for t in tests)
    return [Finding("error", "script-untested", f"{s.relative_to(skill).as_posix()}: no test or feature names it")
            for s in scripts if not names(s, corpus)]


def names(script: Path, corpus: str) -> bool:
    """A test names a script by file name, or, for Python, by importing its module."""
    if script.name in corpus:
        return True
    if script.suffix != ".py":
        return False
    stem = re.escape(script.stem)
    return re.search(
        rf"\b(from\s+(?:[\w.]+\.)?{stem}\s+import|from\s+[\w.]+\s+import\s+[^#\n]*\b{stem}\b|import\s+(?:[\w.]+\.)?{stem}\b)",
        corpus,
    ) is not None


PEP723_BLOCK = re.compile(r"^# /// script\s*\n((?:#(?: .*)?\n)+?)# ///\s*$", re.M)


def pep723_deps(scripts: list[Path]) -> list[str]:
    """Collect PEP 723 inline script dependencies so in-process tests can import scripts."""
    deps: list[str] = []
    for s in scripts:
        m = PEP723_BLOCK.search(s.read_text(errors="replace")[:4096])
        if not m:
            continue
        body = "\n".join(line[2:] if line.startswith("# ") else line[1:] for line in m.group(1).splitlines())
        try:
            import tomllib
            for d in tomllib.loads(body).get("dependencies", []):
                if isinstance(d, str) and d not in deps:
                    deps.append(d)
        except Exception:
            continue
    return deps


def run_tests(skill: Path) -> list[Finding]:
    import os
    import platform

    skill = skill.resolve()  # pytest runs with cwd=skill, so a relative path would point nowhere
    tests = [p for p in skill.rglob("*") if p.is_file() and not in_ignored_dir(p, skill) and is_test_file(p, skill) and p.suffix == ".py"]
    if not tests:
        return []
    uv = shutil.which("uv")
    ignore_opts = ["-o", "norecursedirs=.venv venv node_modules"]
    proj_dir = skill if (skill / "pyproject.toml").exists() else (skill / "scripts" if (skill / "scripts" / "pyproject.toml").exists() else None)
    run_cwd = proj_dir or skill
    env = dict(os.environ)
    if proj_dir and uv:
        venv_py = proj_dir / ".venv" / "bin" / "python"
        if venv_py.exists():
            try:
                subprocess.run([str(venv_py), "-c", ""], capture_output=True, timeout=5)
            except OSError:
                cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
                env["UV_PROJECT_ENVIRONMENT"] = str(
                    cache / "agent-skills" / "validate-venvs" / f"{skill.name}-{sys.platform}-{platform.machine()}"
                )
        cmd = [uv, "run", "--quiet", "--directory", str(proj_dir), "--with", "pytest", "--with", "pytest-bdd",
               "pytest", "-q", *ignore_opts]
    elif uv:
        extra = [arg for d in pep723_deps(scripts_of(skill)) for arg in ("--with", d)]
        cmd = [uv, "run", "--quiet", "--with", "pytest", "--with", "pytest-bdd", "--with", "pyyaml", *extra,
               "pytest", "-q", "-p", "no:cacheprovider", *ignore_opts, str(skill)]
    else:
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *ignore_opts, str(skill)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=TEST_TIMEOUT, cwd=run_cwd, env=env)
    except subprocess.TimeoutExpired:
        return [Finding("error", "tests-failed", f"tests did not finish in {TEST_TIMEOUT} s")]
    if r.returncode != 0:
        tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or ["no output"]
        return [Finding("error", "tests-failed", f"pytest exit {r.returncode}: {tail[0]}")]
    return []


def validate(skill: Path, run: bool = False) -> list[Finding]:
    skill_md = skill / "SKILL.md"
    if not skill_md.is_file():
        raise UsageError(f"{skill}: no SKILL.md")
    fm, body, findings = split_frontmatter(skill_md.read_text(errors="replace"))
    if fm:
        findings += check_frontmatter(fm, skill.resolve().name)
    findings += check_body(skill, body)
    findings += check_text_files(skill)
    findings += check_code(skill)
    if run:
        findings += run_tests(skill)
    return findings


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("skills", nargs="+", type=Path, metavar="SKILL_DIR")
    p.add_argument("--strict", action="store_true", help="advice also fails the run")
    p.add_argument("--run-tests", action="store_true", help="run each skill's own tests")
    a = p.parse_args(argv)
    failed = usage = False
    for skill in a.skills:
        try:
            findings = validate(skill, a.run_tests)
        except UsageError as exc:
            print(exc, file=sys.stderr)
            usage = True
            continue
        label = skill.resolve().name
        for f in findings:
            print(f"{label}: {f.severity} {f.rule}: {f.message}")
        errors = sum(f.severity == "error" for f in findings)
        advice = len(findings) - errors
        print(f"{label}: ok" if not findings else f"{label}: {errors} errors, {advice} advice")
        failed |= errors > 0 or (a.strict and advice > 0)
    return 2 if usage else 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
