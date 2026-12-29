---
name: grill-with-docs
description: Run a relentless interview to sharpen a plan or design while creating and updating ADRs and GLOSSARY.md as you go. Use when the user wants to stress-test an idea and capture domain terms and architectural decisions concurrently. Not for a standalone interview without docs (use grilling) or a full artefact package with vision and specs (use design-thinking).
metadata:
  disable-model-invocation: "true"
---

# Grill With Docs

> **Base definition:** Inherits from Matt Pocock's `grill-with-docs` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/grill-with-docs/SKILL.md`.

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Compose local skills**: load this repo's `grilling` and `domain-modeling` skills so both local override layers apply together.
- **ADRs**: record hard-to-reverse architectural decisions using `architecture-decision-records` (Y-Statement format) rather than informal notes.
- **Interview transport**: route frontier rounds through `grill_round` when available, or `ask_user_question` / `ask_question` otherwise, per `grilling`.

## Gotchas

- Running both skills together does not skip `grilling`'s round-1 Goal Round or `domain-modeling`'s `GLOSSARY.md` format and `_Avoid_` synonym lists.
