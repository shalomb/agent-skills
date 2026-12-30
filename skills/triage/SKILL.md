---
name: triage
description: Move issues through triage roles and write agent-ready briefs, using the repo's real tracker. Use when the user wants to triage issues, a backlog, or labels. Not for writing a full feature spec (use to-spec) or slicing a spec into tickets (use to-tickets).
metadata:
  disable-model-invocation: "true"
---

# Triage

> **Base definition:** Inherits from Matt Pocock's triage skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/triage/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **No `/setup-matt-pocock-skills`**: do not ask for it. Detect the tracker instead, in this order: the local `todo` backlog (`TODO.md`), Jira (via the repo's Jira tooling), then GitHub issues through `gh` (see `github-cli`).
- **Labels**: map the triage roles to what exists. On GitHub run `gh label list` and reuse existing labels (create missing role labels only with the user's consent). In `todo`, express state with the card's status and priority fields. In Jira, use labels or components that already exist.
- Follow the upstream state machine and brief format unchanged otherwise.

## Gotchas

- Never create missing triage role labels on GitHub or Jira without running `gh label list` / checking existing labels and getting the user's consent first.
- Do not ask the user to run `/setup-matt-pocock-skills`; detect the repo's tracker directly.
