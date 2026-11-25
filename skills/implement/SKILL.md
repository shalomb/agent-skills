---
name: implement
description: Implement a spec or ticket test-first in an isolated worktree with atomic signed commits. Use when the user asks to implement, build, or work a ticket.
metadata:
  disable-model-invocation: "true"
---

# Implement

> **Base definition:** Inherits from Matt Pocock's implement skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/implement/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **TDD first**: load `test-driven-development` and `farley-tdd`. Establish proof before code: a failing test, else a characterisation test, else executable verification.
- **Isolation**: work in a git worktree (`using-git-worktrees`), not by switching branches in the main checkout.
- **Commits**: ACP via `git-commit-formatter`; GPG-signed, hooks never bypassed (`git-safety-guardrails`). Commit as soon as each slice is green.
- **Done**: run `verification-before-completion` and show the output before claiming completion.
