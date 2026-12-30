---
name: retro
description: Run a retrospective on a coding session and propose improvements to the agent's environment (skills, AGENTS.md, tooling). Use when a session just finished, went badly, or the user says retro, retrospective, or what should we change. Not for extracting software design principles from a diff (use software-design-principles) or saving session state to resume later (use handoff).
metadata:
  disable-model-invocation: "true"
---

# Retro

> **Base definition:** Inherits from Matt Pocock's retro skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/retro/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Lessons**: record durable engineering takeaways with `software-design-principles` rather than inventing a new store.
- **Backlog**: turn each proposed environment change into a `todo` backlog card (`todo add`), not a bare bullet. Keep ticket ids out of commit messages.
- **Output outside the repo**: write the retro document to `${XDG_CACHE_HOME:-~/.cache}/agent-skills/retro/<repo>/<date>-<slug>.md`. Never commit it and never drop it in the workspace.
- Propose changes; do not apply them to AGENTS.md or skills without the user's go-ahead.

## Gotchas

- Upstream mentions `/code-review` coding standards — locally, map that to `reviewing-adversarially` and `AGENTS.md`.
- Never write or commit retro documents inside the repo; always save under `${XDG_CACHE_HOME:-~/.cache}/agent-skills/retro/<repo>/`.
- Keep `todo` backlog IDs out of commit messages when follow-up items are later implemented.
