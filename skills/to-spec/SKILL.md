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

- **No `/setup-matt-pocock-skills`**: do not ask for it. Publish specs to the repo's shared tracker first when configured — Jira (via `jira-issue-manager`) or GitHub Issues via `gh` (`github-cli`). If no remote tracker is configured (or the user asks for a local spec), write a Markdown spec file (`docs/specs/<slug>.md`, or `${XDG_CACHE_HOME:-~/.cache}/agent-skills/specs/<repo>/<slug>.md` to keep the repo clean) rather than stuffing a multi-section spec into `todo add`.
- **Labels & issue types**: reuse existing tracker labels rather than creating `ready-for-agent` unilaterally. On GitHub, run `gh label list` first and ask before creating any missing label. On Jira, confirm the issue type (e.g. Epic or Story) and reuse existing labels/components. For local Markdown specs, record status in the file header instead of labels.
- **Seams and testing**: use `codebase-design` vocabulary when proposing seams, and align Testing Decisions with `farley-atdd` (name the black-box acceptance seam — public interface plus external dependencies to stub at the boundary), `test-driven-development`, and `farley-tdd`.
- **Domain language and ADRs**: reference `GLOSSARY.md` (`domain-modeling`) and existing ADRs (`architecture-decision-records`) in the touched area.
- **Next steps**: hand off to `to-tickets` to slice the spec into tracer-bullet tickets, or `implement` (multi-ticket spec mode) when tickets are ready.

## Gotchas

- Upstream instructs applying `ready-for-agent` directly — never create that label on GitHub or Jira without asking the user first.
- When both a remote tracker (GitHub/Jira) and a local `todo` backlog exist, confirm where the spec should be published before writing it.
- Never leak private `todo` backlog IDs into a spec published to GitHub or Jira.
