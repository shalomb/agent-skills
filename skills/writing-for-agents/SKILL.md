---
name: writing-for-agents
description: Reference principles for writing documents consumed by AI agents — skills, AGENTS.md, CLAUDE.md, and pointer-reached docs (context pointers, information hierarchy, leading words, pruning). Use when authoring or tightening agent instructions, skill prose, or AGENTS.md files. Not for scaffolding and validating skills (use skill-creator) or splitting a bloated AGENTS.md into progressive-disclosure files (use agent-md-refactor).
---

# Writing For Agents

> **Base definition:** Inherits from Matt Pocock's `writing-for-agents` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/writing-for-agents/SKILL.md`.

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Upstream companion reference**: when writing or editing a skill, also read `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/writing-for-agents/SKILL-MECHANICS.md` for frontmatter, invocation choice, and router skills.
- **Repo skill standards**: when authoring skills in this repository, pair these prose levers with `skill-creator` (`references/principles.md` and `quick_validate.py --run-tests`). Local validation rules win where they are stricter.
- **Related skills**: pair with `asd-ste100` for machine-parsed tool descriptions and error messages, and `agent-md-refactor` when decomposing a bloated `AGENTS.md` or `CLAUDE.md`.

## Gotchas

- The relative link `SKILL-MECHANICS.md` inside the upstream `SKILL.md` resolves under `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/writing-for-agents/`, not this repo's `skills/writing-for-agents/`.
- Prefer positive target instructions ("write one-line comments") over negation-only bans ("don't write long comments"), which pull the unwanted behaviour into context.
