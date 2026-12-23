# Ratchet, Don't Lecture

**Tags:** `Quality`, `Automation`, `Governance`, `Maintainability`
**Related Principles:** [Never-Cut Floor](never-cut-floor.md) — enforce non-negotiable invariants mechanically where possible; [Evidence-First](evidence-first.md) — prefer executable checks over verbal assurances; [Clarity Over Brevity](clarity-over-brevity.md) — mechanical checks catch style and readability regressions that prose rules miss; [Marked Shortcuts](marked-shortcuts.md) — lint markers automatically so unmarked shortcuts cannot slip through.
**Related Augmented Coding Patterns:** [Hooks](https://ai-coding-patterns.dev/patterns/hooks/) — enforce deterministic quality rules at lifecycle boundaries instead of relying on memory; [Offload Deterministic](https://ai-coding-patterns.dev/patterns/offload-deterministic/) — let static analysis, AST queries, and tests verify mechanical rules rather than spending model attention on them; [Decision Guards](https://ai-coding-patterns.dev/patterns/decision-guards/) — pair automated checks with explicit, greppable opt-out annotations when an exception is justified.

## Context/Problem
When a recurring quality failure appears — nested ternaries, untyped boundary casts, swallowed errors, missing validation, or oversized diffs — teams often respond by adding another paragraph to prompts or guidelines. Prose rules decay under context pressure, dilute earlier instructions, and fail silently on fast or low-budget runs. Turning a strict linter on across a whole legacy repository creates the opposite failure: work stalls under hundreds of pre-existing violations.

## Solution/Pattern
Whenever a quality rule can be checked deterministically (by an AST query, linter, type check, or structural test), **encode it as a diff-only ratchet** rather than adding more prompt prose:

- **Gate new and changed lines only**: block regressions immediately without requiring a full-repository cleanup upfront.
- **Reserve prose for judgement calls**: keep instructions and bias prompts short and focused on design decisions that static analysis cannot evaluate.
- **Lower the ceiling over time**: when touching a legacy file, clean up its local violations and ratchet the baseline down so quality moves monotonically upward.
- **Require explicit opt-outs**: when a mechanical rule has a legitimate exception, require a structured inline marker (with a reason) so exceptions remain auditable.

## Example
After adding a readability guideline forbidding nested ternaries and untyped boundary casts, both patterns still appeared in new commits under fast automated loops. Replacing the repeated review comments with a two-second AST check scoped to newly added diff lines stopped regressions immediately without touching legacy files.
