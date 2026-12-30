---
name: wayfinder
description: Plan a chunk of work too big for one session as a map of decision tickets, then resolve them one at a time. Use when an idea is large, foggy, and needs charting before building. Not for mapping existing code structure (use codemap) or slicing a settled spec into build tickets (use to-tickets).
metadata:
  disable-model-invocation: "true"
---

# Wayfinder

> **Base definition:** Inherits from Matt Pocock's wayfinder skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/wayfinder/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Overlap with `codemap`**: wayfinder charts *decisions* about work to come; `codemap` charts the code that exists. Run `codemap` first when the fog is about the current code, and wayfinder when it is about what to build.
- **Tracker & labels**: use the detected tracker (local `todo`, Jira, or `gh`) as in the `triage` skill; no `/setup-matt-pocock-skills`. Do not create `wayfinder:<type>` labels unilaterally: on GitHub run `gh label list` first and ask before creating; on Jira reuse existing labels/components; in `todo`, record the ticket type (`research`, `grilling`, `prototype`) in the card body or section.
- **Research tickets**: resolve `research` tickets via the local `research` skill (capturing cited notes in the repo's research folder or `${XDG_CACHE_HOME:-~/.cache}/agent-skills/research/<repo>/`) instead of pushing throwaway `research/<name>` branches to remote.
- Hand the resolved map to `/to-tickets` and `/implement` (spec mode) rather than building directly.

## Gotchas

- Upstream step 5 pushes throwaway `research/<name>` branches to remote with no PR — avoid pushing unmerged scratch branches to shared remotes; store notes per the local `research` skill and link the path from the ticket.
- Never create `wayfinder:*` labels on GitHub or Jira without the user's consent.
