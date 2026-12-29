---
name: to-spec
description: Turn the current conversation into a structured specification and publish it to the project issue tracker without running a new interview. Use when the user wants to synthesize an already-discussed design or plan into a spec ready for ticketing or implementation. Not for interviewing to sharpen a vague idea (use grilling or design-thinking) or slicing a spec into tickets (use to-tickets).
metadata:
  disable-model-invocation: "true"
---

# To Spec

> **Base definition:** Inherits from Matt Pocock's `to-spec` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/to-spec/SKILL.md`.

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **No `/setup-matt-pocock-skills`**: do not ask for it. Detect the tracker in this order: the local `todo` backlog (`TODO.md` via `todo`), Jira (via `jira-issue-manager`), then GitHub issues via `gh` (`github-cli`).
- **Labels**: reuse existing tracker labels rather than creating `ready-for-agent` unilaterally. On GitHub, run `gh label list` first and ask before creating any missing label.
- **Seams and testing**: use `codebase-design` vocabulary when proposing seams, and align Testing Decisions with `test-driven-development` and `farley-tdd` (test external behaviour at the seam, not implementation details).
- **Domain language and ADRs**: use terms from `GLOSSARY.md` consistently and respect existing ADRs in the touched area.
- **Next steps**: hand off to `to-tickets` to slice the spec into tracer-bullet tickets, or `implement-spec` when tickets are ready.

## Gotchas

- Do not start a new interview — only confirm the proposed test seams with the user before publishing the spec.
- Omit volatile file paths and code snippets from Implementation Decisions unless inlining a trimmed, decision-rich snippet produced by a `prototype`.
