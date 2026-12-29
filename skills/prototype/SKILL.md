---
name: prototype
description: Build a throwaway prototype to answer a design question, sanity-check a state model or logic, or explore UI variants. Use when the user wants to test whether an approach feels right before committing to production code. Not for production implementation (use implement or test-driven-development).
---

# Prototype

> **Base definition:** Inherits from Matt Pocock's `prototype` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/prototype/SKILL.md`.

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Upstream branch references**: read the matching branch guide in the upstream cache:
  - Logic / state-model question: `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/prototype/LOGIC.md`
  - UI / interaction question: `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/prototype/UI.md`
- **Isolation**: keep throwaway code off `main` using a git worktree (`using-git-worktrees`) or a clearly named `prototype/<topic>` branch. Follow `git-safety-guardrails` (keep GPG signing intact) when committing the throwaway branch.
- **Tooling**: run Python prototypes via `uv run` (see `uv`). When sharing an HTML or UI prototype for inspection from the host machine, publish a link via `serve-artefacts` instead of trying to open a local browser.
- **Capture the verdict**: record the settled decision and a pointer to the throwaway branch in the repo's tracker (`todo`, Jira, or `gh`), or in an ADR (`architecture-decision-records`) when the choice is hard to reverse.

## Gotchas

- Relative links (`LOGIC.md`, `UI.md`) inside the upstream `SKILL.md` resolve under `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/prototype/`, not this repo's `skills/prototype/`.
- Never merge throwaway prototype code directly into `main`; fold only the validated decision into production code test-first.
