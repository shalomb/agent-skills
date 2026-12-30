---
name: implement
description: Implement a spec or ticket test-first in an isolated worktree with atomic signed commits. Use when the user asks to implement, build, or work a ticket. Not for orchestrating a multi-ticket spec on an integration branch (use implement-spec) or burning down a plain TODO.md backlog (use ralph-build-agent).
metadata:
  disable-model-invocation: "true"
---

# Implement

> **Base definition:** Inherits from Matt Pocock's implement skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/implement/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Upstream skill names**: map upstream `tdd` → `test-driven-development` and `code-review` → `reviewing-adversarially` (no local `code-review` skill exists).
- **ATDD + TDD first**: for user-visible behaviour, establish an outer failing acceptance check through the public interface (`farley-atdd` / `adzic-bdd`) before dropping into inner unit TDD (`test-driven-development`). For internal/legacy work, start with a failing unit or characterisation test. Never weaken Layer 1–2 specs/DSL to get green; update Layer 3 drivers only when *how* changes.
- **Tracker**: detect the tracker (`todo`, Jira via `jira-issue-manager`, or GitHub via `gh`). For `todo`, run `todo claim <id>` before starting and `todo done <id> --commit HEAD` once green.
- **Isolation**: work in a git worktree (`using-git-worktrees`), not by switching branches in the main checkout.
- **Commits**: ACP via `git-commit-formatter`; GPG-signed, hooks never bypassed (`git-safety-guardrails`). Commit as soon as each slice is green.
- **Done & handoff**: run `verification-before-completion` and show the output before claiming completion, then hand off to `landing` (`/polish` / `/land`) to merge and clean up the worktree.

## Gotchas

- Upstream calls `code-review` and `tdd` — always use local `reviewing-adversarially` and `test-driven-development` instead.
- Keep private `todo` backlog IDs out of commit messages, branch names, and PR descriptions.
- Never bypass pre-commit hooks or GPG signing (`git-safety-guardrails`).
