---
name: improve-codebase-architecture
description: Scan a codebase for deepening opportunities and propose refactors that turn shallow modules into deep ones. Use when the user asks to improve architecture, find refactors, or make code more testable and navigable.
metadata:
  disable-model-invocation: "true"
---

# Improve Codebase Architecture

> **Base definition:** Inherits from Matt Pocock's improve-codebase-architecture skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/improve-codebase-architecture/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Vocabulary**: layer over the local `codebase-design` skill for the deep-module language; use `domain-modeling` for the glossary and ADRs.
- **Map first**: use `codemap` (and `ast-grep` / `git-forensics` for hotspots) to survey structure and churn before proposing anything.
- Record accepted decisions as ADRs (`architecture-decision-records`); keep the report outside the repo unless the user asks to commit it.
