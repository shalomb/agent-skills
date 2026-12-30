---
name: wait-what
description: Stop and re-pitch the last message because it did not land. Use when the user says wait, what, I don't follow, or re-explain that. Not for a structured design interview (use grilling) or multi-session teaching (use teach).
metadata:
  disable-model-invocation: "true"
---

# Wait, What?

> **Base definition:** Inherits from Matt Pocock's wait-what skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/wait-what/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- Any clarifying question you need to ask goes through `ask_user_question` (or `ask_question`), not free text.
- Keep to the upstream style: short context, Simplified Technical English, terms from `GLOSSARY.md`.

## Gotchas

- Do not repeat the same explanation with more words — cut jargon, lead with the concrete point, and use `GLOSSARY.md` terms consistently.
