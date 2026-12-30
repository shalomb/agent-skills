---
name: to-tickets
description: Break a plan, spec, or the current conversation into a set of tracer-bullet tickets, each declaring its blocking edges, published to the configured tracker (edges as text in one file per ticket locally, or native blocking links on a real tracker). Use when slicing an agreed spec or plan into vertical implementation tickets. Not for writing the spec itself (use to-spec) or navigating existing backlog tasks (use todo-navigator).
metadata:
  disable-model-invocation: "true"
---

# To Tickets

> **Base definition:** Inherits from Matt Pocock's `to-tickets` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/to-tickets/SKILL.md`. Run `make sync-upstream` to refresh upstream.

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Local tracker**: when the configured tracker is this repo's backlog, publish each ticket with `todo add` (one card per ticket, blocking edges in the card body) rather than inventing a file layout. Keep ticket ids out of commit messages, branch names and PRs.
- If the tracker and triage vocabulary were not provided, do not ask for `/setup-matt-pocock-skills`; detect the tracker in this order: the local `todo` backlog (`TODO.md`), Jira (via the repo's Jira tooling), then GitHub issues through `gh`.

## Lifecycle principles

Catalogue principles for this phase: [references/lifecycle-principles.md](references/lifecycle-principles.md). Read it before slicing.

## Gotchas

- When publishing to the local `todo` backlog, use `todo add` (one card per ticket) instead of creating ad-hoc `.scratch/` ticket files.
- Never leak private `todo` IDs into commit messages, branch names, or PR descriptions.
