---
name: domain-modeling
description: Build and sharpen a project's domain model. Use when discussing codebase terminology, writing or editing a GLOSSARY.md, or recording or editing an ADR. Not for standalone architectural decision authoring (use architecture-decision-records) or a full design interview with live glossary/ADR updates (use grilling in live-docs mode).
---

# Domain Modeling

> **Base definition:** Inherits from Matt Pocock's `domain-modeling` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/domain-modeling/SKILL.md`. Run `make sync-upstream` to refresh upstream.

Actively build and sharpen the project's domain model as you design. Read the upstream skill file above for the foundational rules on context file structure (`GLOSSARY.md`, `GLOSSARY-MAP.md`), challenging terms, sharpening fuzzy language, stress-testing concrete scenarios, and cross-referencing with code.

## Local Overrides & Biases

### 1. Update GLOSSARY.md Inline
When a term is resolved, update `GLOSSARY.md` right there. Don't batch these up: capture them as they happen. Use the format in [GLOSSARY-FORMAT.md](./references/GLOSSARY-FORMAT.md).
`GLOSSARY.md` should be totally devoid of implementation details. Do not treat `GLOSSARY.md` as a spec, a scratch pad, or a repository for implementation decisions. It is a glossary and nothing else.

### 2. Mandatory Architecture Decision Records Guardrail
Only offer to create an ADR when all three conditions from upstream are met:
1. **Hard to reverse**: the cost of changing your mind later is meaningful.
2. **Surprising without context**: a future reader will wonder "why did they do it this way?".
3. **The result of a real trade-off**: there were genuine alternatives and you picked one for specific reasons.

**STRICT ENFORCEMENT**: Before writing any ADR (including during `/grill-me`, `/plan`, or `design-thinking` sessions), you MUST load and enforce the `architecture-decision-records` skill (`SKILL.md` and `references/adr-template.md`). Every ADR must satisfy:
- **The Decomposition Gate**: Exactly one single architectural decision per ADR (never a compound "God Decision").
- **Prioritized Decision Drivers** and the standardized 8-row **Y-Statement**.
- **Domain Quality Framework Alignment** and **Architectural Reification**.
- **Multi-Criteria Comparison Matrix** evaluating discarded alternatives against the chosen option.

## Gotchas

- Never put implementation details, file paths, or ticket notes in `GLOSSARY.md` — keep it strictly a domain vocabulary.
- Never write an informal ADR; load `architecture-decision-records` first and enforce one decision per ADR.

