#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Copy the declarative-repository template into a repo at a compliance level.

Never overwrites an existing file; prints created/skipped. Placeholder filling
beyond mechanical values (name, level, type, owner, role paths) is the agent's job.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

TEMPLATE = Path(__file__).resolve().parent.parent / "references" / "declarative-repository" / "template"

# Files added by each level (cumulative). L2/L3 add no template files: they are
# behaviours (scenarios, merge gate, contracts) the agent builds with the repo.
LEVEL_FILES = {
    0: ["catalog-info.yaml", "README.md", "CODEOWNERS"],
    1: ["AGENTS.md", "GLOSSARY.md", "CHANGELOG.md", "product/vision.md",
        "briefs/BR-000-template/brief.md", "architecture/context-map.md",
        "architecture/ADRs/ADR-0000-template.md"],
}

# Opt-in 4-layer ATDD skeleton directories (--with-atdd) and default role map.
ATDD_DIRS = [
    "tests/acceptance/specs",
    "tests/acceptance/dsl",
    "tests/acceptance/drivers",
    "tests/acceptance/stubs",
    "tests/unit",
    "tests/fitness",
]

ATDD_DEFAULT_ROLES = {
    "scenarios": "tests/acceptance/specs/,tests/acceptance/dsl/",
    "tests": "tests/unit/,tests/acceptance/drivers/,tests/acceptance/stubs/",
    "fitness": "tests/fitness/",
}


def files_for(level: int) -> list[str]:
    out: list[str] = []
    for lv in range(0, min(level, 1) + 1):
        out += LEVEL_FILES[lv]
    return out


def effective_roles(raw_roles: list[str], with_atdd: bool) -> dict[str, str]:
    roles: dict[str, str] = dict(ATDD_DEFAULT_ROLES) if with_atdd else {}
    for role in raw_roles:
        key, sep, val = role.partition("=")
        if not sep or not key:
            raise ValueError(f"invalid --role {role!r}; expected KEY=VALUE")
        roles[key] = val
    return roles


def fill(rel: str, text: str, a: argparse.Namespace, roles: dict[str, str]) -> str:
    text = text.replace("<repo-name>", a.name)
    if rel == "README.md" and a.description:
        text = text.replace("<One sentence: what this bounded context does, and for whom.>", a.description)
    if rel == "CODEOWNERS" and a.owner:
        text = text.replace("<@org/team>", a.owner)
    if rel == "catalog-info.yaml":
        text = text.replace('declarative-repo/level: "L1"', f'declarative-repo/level: "L{a.level}"')
        if a.description:
            text = text.replace("<one line: what this bounded context does>", a.description)
        if a.type:
            text = text.replace("<service | library | website | infrastructure>", a.type)
        if a.owner:
            text = text.replace("<team>", a.owner)
        for key, val in roles.items():
            text = re.sub(rf'(declarative-repo/(?:role|station)\.{re.escape(key)}: )"[^"]*"',
                          lambda m: f'{m.group(1)}"{val}"', text)
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--target", type=Path, default=Path("."))
    ap.add_argument("--name", help="repo name (default: target directory name)")
    ap.add_argument("--level", default="L1", choices=["L0", "L1", "L2", "L3"])
    ap.add_argument("--description", default="")
    ap.add_argument("--type", default="", help="service | library | website | infrastructure")
    ap.add_argument("--owner", default="")
    ap.add_argument("--role", action="append", default=[], metavar="KEY=VALUE",
                    help="plane-map role or station, e.g. code=src, tests=colocated, commit='make test'")
    ap.add_argument("--with-atdd", action="store_true",
                    help="create 4-layer ATDD directories and pre-fill scenarios/tests/fitness roles unless overridden")
    a = ap.parse_args()
    try:
        roles = effective_roles(a.role, a.with_atdd)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    a.level = int(a.level[1])
    target = a.target.resolve()
    a.name = a.name or target.name
    target.mkdir(parents=True, exist_ok=True)

    created, skipped = [], []
    for rel in files_for(a.level):
        dest = target / rel
        if dest.exists():
            skipped.append(rel)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(fill(rel, (TEMPLATE / rel).read_text(encoding="utf-8"), a, roles), encoding="utf-8")
        created.append(rel)

    if a.with_atdd:
        for rel_dir in ATDD_DIRS:
            d = target / rel_dir
            gitkeep = d / ".gitkeep"
            if d.exists():
                skipped.append(f"{rel_dir}/")
                continue
            d.mkdir(parents=True, exist_ok=True)
            gitkeep.write_text("", encoding="utf-8")
            created.append(f"{rel_dir}/")

    for rel in created:
        print(f"created {rel}")
    for rel in skipped:
        print(f"skipped {rel} (exists)")
    left = sorted(
        r for r in created
        if not r.endswith("/") and "<" in (target / r).read_text(encoding="utf-8")
    )
    if left:
        print("placeholders remaining in: " + ", ".join(left))
    return 0


if __name__ == "__main__":
    sys.exit(main())
