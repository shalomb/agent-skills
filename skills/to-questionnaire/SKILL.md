---
name: to-questionnaire
description: Turn a decision you cannot fully answer into a questionnaire for someone else. Use when the user needs input from a stakeholder or expert. Not for interviewing the user directly (use grilling) or documenting a settled decision (use architecture-decision-records).
metadata:
  disable-model-invocation: "true"
---

# To Questionnaire

> **Base definition:** Inherits from Matt Pocock's to-questionnaire skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/to-questionnaire/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Grill the send** through `ask_user_question` (or `ask_question`): who it goes to, what you need back. Do not interrogate in free text.
- Save the questionnaire outside the repo (`${XDG_CACHE_HOME:-~/.cache}/agent-skills/questionnaires/<repo>/`) unless the user names a path.

## Gotchas

- Do not drop generated questionnaires into the working tree unless the user explicitly asks to commit them.
- Clarify the recipient and what decision hinges on their answer before drafting questions.
