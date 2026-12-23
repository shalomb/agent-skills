# Marked Shortcuts

**Tags:** `Technical Debt`, `Simplicity`, `Traceability`
**Related Principles:** [Smallest Complete Change](smallest-complete-change.md) — shortcuts are how small changes stay honest about their limits; [Declared Load](declared-load.md) — the limit is usually a load; [Evidence-First](evidence-first.md) — a marked shortcut is a decision, not a review finding.
**Related Augmented Coding Patterns:** [Decision Guards](https://ai-coding-patterns.dev/patterns/decision-guards/) — inline markers pointing to concise rationales that stop agents and reviewers from "fixing" intentional tradeoffs; [Obedient Contractor](https://ai-coding-patterns.dev/obstacles/obedient-contractor/) *(obstacle)* — short-term mindset leaves behind unmarked quick fixes that silently become technical debt.

## Context/Problem
A simple solution with a known limit is often the right call: an in-memory list instead of a database, a linear scan instead of an index. Unmarked, the limit is forgotten. "Later" becomes "never", until the limit is crossed in production and nobody remembers it was deliberate. Unmarked shortcuts are also re-flagged in every review.

## Solution/Pattern
Mark every deliberate shortcut where it lives, with its limit and the trigger to revisit it:

```
# shortcut: <the limit>, <when to upgrade>
# shortcut: loads all rows into memory, revisit above 1M rows
```

- **Mark** it when you take it (build phase), never after.
- **Plan**: a marker is a deferred ticket. Planning can lift markers into the backlog.
- **Review**: a marker that names its limit is a decision, not a finding, unless the declared load already crosses it. A deliberate-looking shortcut without a marker is a finding.
- **Done**: no new shortcut leaves without a marker, and no marker leaves without a trigger.

Collect the ledger with a grep over comment markers:

```bash
git grep -nE '(#|//|/[*]|--) ?shortcut:'
```

A marker with no upgrade trigger is the one that silently rots; flag it.

## Example
A CLI cached results in a process-local dictionary, fine for one user. The author wrote `# shortcut: per-process cache, move to shared cache if run as a service`. Six months later a plan to run it as a service lifted the marker into a ticket instead of rediscovering the problem in an incident.

*Adapted from the "ponytail" prompt by Dietrich Gebert (MIT), rewritten for this catalogue.*
