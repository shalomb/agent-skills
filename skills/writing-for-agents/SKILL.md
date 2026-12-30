---
name: writing-for-agents
description: >
  Write, tighten, and refactor documents consumed by AI agents — skills,
  AGENTS.md, CLAUDE.md, and pointer-reached docs (context pointers, information
  hierarchy, progressive disclosure, leading words, pruning). Use when
  authoring or tightening agent instructions, skill prose, or splitting a
  bloated AGENTS.md or CLAUDE.md into organized linked files. Not for
  scaffolding and validating Agent Skill folders (use skill-creator).
---

# Writing For Agents

> **Base definition:** Inherits from Matt Pocock's `writing-for-agents` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/writing-for-agents/SKILL.md`.

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Upstream companion reference**: when writing or editing a skill, also read `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/writing-for-agents/SKILL-MECHANICS.md` for frontmatter, invocation choice, and router skills.
- **Refactoring a bloated `AGENTS.md` / `CLAUDE.md`**: read [references/refactor-agent-md.md](references/refactor-agent-md.md) when decomposing a monolithic agent instruction file into a minimal root plus linked progressive-disclosure docs (find contradictions → extract essentials → group → structure → prune).
- **Repo skill standards**: when authoring skills in this repository, pair these prose levers with `skill-creator` (`references/principles.md` and `quick_validate.py --run-tests`). Local validation rules win where they are stricter.
- **Related skills**: pair with `asd-ste100` for machine-parsed tool descriptions and error messages.

## Gotchas

- The relative link `SKILL-MECHANICS.md` inside the upstream `SKILL.md` resolves under `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/writing-for-agents/`, not this repo's `skills/writing-for-agents/`.
- Prefer positive target instructions ("write one-line comments") over negation-only bans ("don't write long comments"), which pull the unwanted behaviour into context.
