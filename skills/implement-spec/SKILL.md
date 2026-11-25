---
name: implement-spec
description: Implement a whole spec and its tickets on one integration branch, test-first, with atomic signed commits. Use when a spec plus tickets exist and the user wants it all built.
metadata:
  disable-model-invocation: "true"
---

# Implement Spec

> **Base definition:** Inherits from Matt Pocock's implement-spec skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/implement-spec/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- Apply every override from the `implement` skill: TDD-first, worktree isolation, ACP signed commits, verification before completion.
- **The integration branch lives in a worktree**; ticket branches or sub-agent writers each get their own worktree (`using-git-worktrees`).
- **Tracker**: use the detected tracker (local `todo`, Jira, or `gh`) as in the `triage` skill. Do not ask for `/setup-matt-pocock-skills`. Close tickets the way that tracker closes work (`todo done <id> --commit HEAD`).
