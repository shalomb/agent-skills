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
        "product/prds/PRD-001-example.md", "architecture/context-map.md",
        "architecture/ADRs/ADR-0000-template.md"],
}


def files_for(level: int) -> list[str]:
    out: list[str] = []
    for lv in range(0, min(level, 1) + 1):
        out += LEVEL_FILES[lv]
    return out


def fill(rel: str, text: str, a: argparse.Namespace) -> str:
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
        for role in a.role:
            key, _, val = role.partition("=")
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
    a = ap.parse_args()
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
        dest.write_text(fill(rel, (TEMPLATE / rel).read_text(encoding="utf-8"), a), encoding="utf-8")
        created.append(rel)
    for rel in created:
        print(f"created {rel}")
    for rel in skipped:
        print(f"skipped {rel} (exists)")
    left = sorted(r for r in created if "<" in (target / r).read_text(encoding="utf-8"))
    if left:
        print("placeholders remaining in: " + ", ".join(left))
    return 0


if __name__ == "__main__":
    sys.exit(main())
