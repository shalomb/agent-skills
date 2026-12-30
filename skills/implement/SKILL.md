---
name: implement
description: Implement a ticket or a whole multi-ticket spec test-first in isolated worktrees with atomic signed commits. Use when the user asks to implement, build, or work a ticket, or build a full spec and its tickets on an integration branch. Not for burning down a plain TODO.md backlog (use ralph-build-agent or agent-mux) or driving a locked done_check goal with sub-agents (use drive).
metadata:
  disable-model-invocation: "true"
---

# Implement

> **Base definitions:** Inherits from Matt Pocock's upstream skills cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/`:
> - Single ticket: `implement/SKILL.md`
> - Multi-ticket spec on an integration branch: `implement-spec/SKILL.md`

Read the matching base file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **ATDD + TDD first**: for user-visible behaviour, establish an outer failing acceptance check through the public interface (`farley-atdd` / `adzic-bdd`) before dropping into inner unit TDD (`test-driven-development` and `farley-tdd`). For internal/legacy work, start with a failing unit or characterisation test. Never weaken Layer 1–2 specs/DSL to get green; update Layer 3 drivers only when *how* changes.
- **Isolation**: work in a git worktree (`using-git-worktrees`), not by switching branches in the main checkout. In multi-ticket spec mode, the integration branch lives in a worktree and each ticket branch or parallel sub-agent writer gets its own worktree.
- **Tracker (spec mode)**: use the detected tracker (local `todo`, Jira, or `gh`) as in `triage`. Do not ask for `/setup-matt-pocock-skills`. Close tickets the way that tracker closes work (e.g., `todo done <id> --commit HEAD`).
- **Commits**: ACP via `git-commit-formatter`; GPG-signed, hooks never bypassed (`git-safety-guardrails`). Commit as soon as each slice is green.
- **Done**: run `verification-before-completion` and show the output before claiming completion.

## Gotchas

- Never switch branches in the main checkout when a worktree is available.
- Never claim completion on green unit tests alone when an outer acceptance check exists.
