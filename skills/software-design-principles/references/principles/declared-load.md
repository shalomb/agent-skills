# Declared Load

**Tags:** `Scalability`, `Performance`, `Concurrency`, `Shift-Left`
**Related Principles:** [Commensurate Scaling](commensurate-scaling.md) — how to grow once the load is known; [Scope Before Code](scope-before-code.md) — load is part of what a change must be designed for; [Smallest Complete Change](smallest-complete-change.md) — no scale machinery beyond the declared load.
**Related Augmented Coding Patterns:** [Check Alignment](https://ai-coding-patterns.dev/patterns/check-alignment/) — make assumptions explicit before implementation so load constraints are agreed upfront; [Decision Guards](https://ai-coding-patterns.dev/patterns/decision-guards/) — record the load rationale inline so later refactors do not undo or over-engineer past the declared limit.

## Context/Problem
Whether code is correct at scale depends on a load nobody wrote down. A script one person runs is judged against an imaginary million users and gets over-built: caches, queues and sharding nobody needs. A shared service is judged as if one person used it and ships check-then-write races, a query per item, or lists that only grow. Reviewers argue about scale because each assumes a different load.

## Solution/Pattern
State the expected load early and in writing, then judge every scale decision against it:

- **Declare**: who and what runs this, how often, how much data, how many processes at once. Look for it in the README, deploy config or spec; if absent, state an assumption and ask.
- **Design to it**: build what the declared load needs, no more ([Smallest Complete Change](smallest-complete-change.md)). Name the limit where the design stops holding.
- **Judge against it**: a scale finding counts only if the declared load crosses it. Typical findings at load: check-then-write races, the same work repeated by every process, memory or lists that only grow, a query per item, quadratic work on large input, per-process state that must be shared.

## Example
A nightly report job loaded all rows into memory. A reviewer flagged it as unscalable. The declared load (one run per night, at most 50,000 rows) made it a non-finding; the design noted its limit ("revisit above 1M rows"). The same pattern in a request handler serving many users at once would be a must-fix.

*Adapted from the "ponytail" prompt by Dietrich Gebert (MIT), rewritten for this catalogue.*
