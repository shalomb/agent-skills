# Scope Before Code

**Tags:** `Impact Analysis`, `Blast-Radius`, `Shift-Left`, `Refactoring`
**Related Principles:** [Smallest Complete Change](smallest-complete-change.md) — scope defines what "complete" must reach; [Never-Cut Floor](never-cut-floor.md) — scope finds the trust boundaries and data the change touches; [Principle of Least Privilege](least-privilege.md) — both keep a blast radius explicit and small.
**Related Augmented Coding Patterns:** [Check Alignment](https://ai-coding-patterns.dev/patterns/check-alignment/) — verify understanding of architecture and planned changes before any code is written; [Plan for Easy Review](https://ai-coding-patterns.dev/patterns/plan-for-easy-review/) — shift understanding of the surrounding system left into planning so scope is not discovered during a huge PR review; [Surface Change Attractors](https://ai-coding-patterns.dev/patterns/surface-change-attractors/) — mine git history for co-changing files and hotspots to reveal hidden blast radius before refactoring.

## Context/Problem
Changes are designed, planned and built against the file in front of you. What the change reaches (callers, tests, fixtures, config, exports, stored data, other systems) is discovered late: in review, in CI, or in production when a caller breaks. Found late, scope is expensive; found by a reviewer reading only the diff, it is often not found at all.

## Solution/Pattern
Before writing code, list everything the change must reach, and what it could break for users:

- **Reach**: callers of every function whose signature, return value or behaviour changes; the tests, fixtures, config and exports that depend on it.
- **Harm**: data it could destroy or expose, callers that would stop working, other systems that consume its output.

That list is the scope. Extra features are not scope. Shift the work left: each phase declares or refines scope, and later phases check against the declaration instead of rediscovering it.

| Phase | Scope work |
|---|---|
| Discover | Name the systems, data and users the change touches. |
| Specify | Pin the existing behaviour that must not change. |
| Plan | Each ticket declares the files, callers and contracts it reaches. |
| Build | Run an impact check (importers, callers) before the first test. |
| Debug | Find every caller of the faulty code; fix the root cause once. |
| Review | Read the callers, not only the diff; check the change stayed inside and reached all of its declared scope. |
| Done | Confirm every place in scope was updated and its tests ran. |

## Example
A function's return type changed from a list to an iterator. The diff and its unit test looked correct. Two callers indexed the result (`items[0]`) and broke in production. Listing callers before the change (`rg -n 'load_items\('`, or `codemap --importers`) puts both in scope, so the ticket updates them in the same change.

*Adapted from the "ponytail" prompt by Dietrich Gebert (MIT), rewritten for this catalogue.*
