---
name: improve-codebase-architecture
description: Scan a codebase for deepening opportunities and propose refactors that turn shallow modules into deep ones. Use when the user asks to improve architecture, find refactors, or make code more testable and navigable. Not for designing a single module interface on demand (use codebase-design) or implementing an already-scoped refactor (use implement).
metadata:
  disable-model-invocation: "true"
---

# Improve Codebase Architecture

> **Base definition:** Inherits from Matt Pocock's improve-codebase-architecture skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/improve-codebase-architecture/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Vocabulary**: layer over the local `codebase-design` skill for the deep-module language; use `domain-modeling` for the glossary and ADRs.
- **Map first**: use `codemap` (and `ast-grep` / `git-forensics` for hotspots) to survey structure and churn before proposing anything.
- **Report location & viewing**: write the visual HTML report outside the repo to `${XDG_CACHE_HOME:-~/.cache}/agent-skills/reports/<repo>/` (unless the user asks to commit it) and publish a link via `serve-artefacts` instead of trying to open a local browser.
- Record accepted decisions as ADRs (`architecture-decision-records`).

## Gotchas

- Do not commit the generated HTML architecture report into the repository unless the user explicitly asks to track it.
- Do not start refactoring immediately after scanning — confirm the chosen deepening candidate through `grilling` and `domain-modeling` first.
