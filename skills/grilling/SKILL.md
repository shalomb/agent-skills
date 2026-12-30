---
name: grilling
description: Grill the user about a plan, goal, decision or idea in frontier rounds, with the goal elicited first, sketch-and-correct questions, and optional live ADR/GLOSSARY capture. Use when the user wants to stress-test their thinking, define a goal, sharpen a design while updating ADRs and GLOSSARY.md, or says grill me or grilling. Not for a full feature design artefact package with vision and specs (use design-thinking).
---

# Grilling

> **Base definition:** Inherits from Matt Pocock's grilling skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/grilling/SKILL.md`

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

### Transport

- If the `grill_round` tool exists, send every round through it and pass `record_dir`. Follow `design-thinking/references/grill-rounds.md` for the file format. Otherwise use the upstream chat format.
- Round 1 states the stance (long horizon or mid-execution) as a pre-selected question.

### The goal round (Goldratt)

Make round 1 the goal round, with the stance question. Elicit the goal before any design decision, unless a locked goal or approved spec already exists. The owner sets the goal; everything else is a necessary condition or a means.

1. **Pains, not goals.** Draft 3 to 7 undesirable effects (UDEs) from what you can read. Ask the user to tick, strike or add.
2. **Goal Tree.** Propose one goal sentence, 3 to 5 critical success factors, and the necessary conditions under each. Reject a goal that names a solution (task leakage): restate it as an outcome.
3. **Conflicts.** If two wants pull apart, show an Evaporating Cloud: the shared need, the two wants, the assumption that makes them clash.
4. **Negative branches.** Ask "if we reach this goal, what bad effect follows?" The answers become anti-goals and a kill criterion.

Map the result onto the goal contract when `goal_propose` exists: goal → `outcome`, necessary conditions → `done_check`, negative branches → `anti_goals` and `pre_mortem`. Draft only; the user locks it.

### Sketch, then correct

People recognise better than they recall. Act as a police artist, not as a form:

- Show a concrete sketch before you ask: the day-after-done demo, an example output, a failing scenario, or an ASCII mock.
- For a load-bearing fork, show 2 or 3 concrete variants and ask which is closest. Do not ask an open "what do you want?".
- Pre-select the recommendation. Silence accepts it.
- Raise fidelity in steps: one-line outcome → example → scenario → contract.
- If the user corrects the same feature twice, it is tacit knowledge: give it a dedicated question next round.

### Live-Docs Mode (ADRs + `GLOSSARY.md`)

When the user asks to capture domain terms and architectural decisions concurrently during the interview (formerly `grill-with-docs`):

- Also follow `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/grill-with-docs/SKILL.md` if present, and load this repo's `domain-modeling` skill.
- Record hard-to-reverse decisions using `architecture-decision-records` (Y-Statement format) rather than informal notes.
- Do not skip Round 1's Goal Round or `domain-modeling`'s `GLOSSARY.md` format and `_Avoid_` synonym lists.

### Gotchas

- A goal with no measure is a wish. Ask for the measure in the same round as the goal.
- A UDE list written only by the agent biases the goal. Always let the user strike items.
- Variants that differ only in wording waste the round. Each variant must change an outcome the user can see.
- Before the final review, run one adversarial stress-test round (`waf.*`), as in `design-thinking`.

## See also

- `design-thinking`: the full design session and the artefact package. It uses this skill for its rounds.
- Operator choice by artefact: the vault note `gaia/intent-governance/Intent Elicitation.md` (sections 5 and 6).
