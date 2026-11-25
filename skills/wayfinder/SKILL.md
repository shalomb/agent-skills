---
name: wayfinder
description: Plan a chunk of work too big for one session as a map of decision tickets, then resolve them one at a time. Use when an idea is large, foggy, and needs charting before building.
metadata:
  disable-model-invocation: "true"
---

# Wayfinder

> **Base definition:** Inherits from Matt Pocock's wayfinder skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/wayfinder/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Overlap with `codemap`**: wayfinder charts *decisions* about work to come; `codemap` charts the code that exists. Run `codemap` first when the fog is about the current code, and wayfinder when it is about what to build.
- **Tracker**: use the detected tracker (local `todo`, Jira, or `gh`) as in the `triage` skill; no `/setup-matt-pocock-skills`.
- Hand the resolved map to `/to-tickets` and `/implement-spec` rather than building directly.
