# Consolidate on the Third Copy

**Tags:** `Maintainability`, `Reuse`, `Modularity`, `Tech Debt`
**Related Principles:** [Smallest Complete Change](smallest-complete-change.md) — reuse existing helpers before writing another copy; [Scope Before Code](scope-before-code.md) — locate sibling copies before patching duplicated logic; [Marked Shortcuts](marked-shortcuts.md) — when a third copy is kept deliberately, mark its rationale and consolidation trigger.
**Related Augmented Coding Patterns:** [Borrow Behaviors](https://ai-coding-patterns.dev/patterns/borrow-behaviors/) — reuse existing verified behaviour instead of re-implementing it from scratch; [Decision Guards](https://ai-coding-patterns.dev/patterns/decision-guards/) — record deliberate duplication inline so future readers know it was chosen, not accidental; [Obedient Contractor](https://ai-coding-patterns.dev/obstacles/obedient-contractor/) *(obstacle)* — staying strictly inside a narrow task boundary leads to copying helpers rather than extracting shared seams.

## Context/Problem
Isolated worktrees, narrow file-scope rules, and "prefer additive changes" habits push agents and developers to copy helpers, scripts, and validation logic across sibling packages. One duplicate is often cheaper than a premature abstraction, because two callers may still diverge. Unchecked copying beyond that point forces every later bug fix or security patch to be applied in lockstep across N places — and the first missed copy becomes a silent regression.

## Solution/Pattern
Tolerate one deliberate copy when two callers may still evolve independently, but treat the **third copy** of non-trivial logic or infrastructure as a mandatory decision point:

1. **Consolidate** into a single shared module or script with a narrow, tested interface; or
2. **Record the intentional copy** explicitly (an ADR or a `shortcut:` marker naming why independent copies are preferred and what triggers consolidation).

Rules that keep it honest:
- **Never silently create copy #3+**: search the repository for existing helpers or scripts before adding another copy.
- **Patch all siblings on a bug fix**: if you fix a defect or security issue in duplicated code, locate and update every sibling copy in the same change (or consolidate them right then).
- **Keep shared seams narrow**: extract only the stable core that all three callers genuinely share, not a kitchen-sink utility bag.

## Example
Three sibling services each carried their own copy of a contract-verification script and a temporary-directory guard. Every path-safety fix and schema check change had to be committed three times in lockstep. Consolidating the shared validator into one tested helper turned three-way maintenance into a single change.
