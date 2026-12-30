---
name: implement-spec
description: Implement a whole spec and its tickets on one integration branch, test-first, with atomic signed commits. Use when a spec plus tickets exist and the user wants it all built. Not for a single ticket (use implement), a plain TODO.md backlog without a spec (use ralph-build-agent or agent-mux), or a locked done_check goal (use drive).
metadata:
  disable-model-invocation: "true"
---

# Implement Spec

> **Base definition:** Inherits from Matt Pocock's implement-spec skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/implement-spec/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Upstream skill names**: map upstream `tdd` → `test-driven-development` and `code-review` → `reviewing-adversarially` (no local `code-review` skill exists).
- Apply every override from the `implement` skill: ATDD + TDD-first (`farley-atdd`, `test-driven-development`), worktree isolation, ACP signed commits, verification before completion.
- **The integration branch lives in a worktree**; ticket branches or sub-agent writers each get their own worktree (`using-git-worktrees`).
- **Exploration notes**: save shared exploration notes outside the repo under `${XDG_CACHE_HOME:-~/.cache}/agent-skills/specs/<repo>/` (never `/tmp`).
- **Tracker**: use the detected tracker (local `todo`, Jira, or `gh`) as in the `triage` skill. Do not ask for `/setup-matt-pocock-skills`. For `todo`, each implementer claims its ticket (`todo claim <id>` with a unique `TODO_OWNER`) and marks it done when merged to the integration branch (`todo done <id> --commit <merge-sha>`), rather than stamping all tickets with the final review-fix `HEAD`.
- **Landing**: once the integration branch is reviewed and green, hand off to `landing` (`/polish` / `/land`).

## Gotchas

- Upstream calls `tdd` and `code-review` — always load local `test-driven-development` and `reviewing-adversarially` instead.
- Never put private `todo` IDs in draft or final PR closing references — only GitHub or Jira issue references belong in PR bodies.
- Step 9 cleans up only per-ticket implementer worktrees; keep the integration branch's own worktree until `landing` finishes.
