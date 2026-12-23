# Split Before Appending

**Tags:** `Architecture`, `Modularity`, `Maintainability`, `Refactoring`
**Related Principles:** [Smallest Complete Change](smallest-complete-change.md) — minimize moving parts without letting one file absorb unrelated responsibilities; [Clarity Over Brevity](clarity-over-brevity.md) — keep modules small enough to hold in one mental model; [Scope Before Code](scope-before-code.md) — inspect importers and hotspots before choosing where new code goes.
**Related Augmented Coding Patterns:** [Big Chunk Working](https://ai-coding-patterns.dev/anti-patterns/big-chunk-working/) *(anti-pattern)* — shipping large, tangled changes that outgrow reviewability; [Plan for Easy Review](https://ai-coding-patterns.dev/patterns/plan-for-easy-review/) — shape boundaries ahead of time so each change is small and easy to audit; [Surface Change Attractors](https://ai-coding-patterns.dev/patterns/surface-change-attractors/) — use churn and fan-in history to spot hotspots before appending to them.

## Context/Problem
Diff-minimization habits reward bolting one more handler, branch, or subcommand onto an existing file. Every individual change looks small and safe, yet across dozens of iterations the file crosses a legibility and coupling ceiling: it grows past a thousand lines, accumulates dozens of importers, and turns into a merge-conflict magnet where every future edit carries hidden blast radius.

## Solution/Pattern
When a change lands on a file that has already crossed its legibility or coupling ceiling (for example, a high-churn module over ~500 lines or a hub imported across most of a subsystem), **extract a cohesive seam first** — or split the new responsibility into its own module — instead of appending another branch.

Concrete rules:
- **Check the target before editing**: look at file size, recent churn, and importer count before deciding to append.
- **Make splits deep, not shallow**: extract a real boundary with a narrow interface that hides complexity, never a pass-through wrapper that just moves lines around.
- **Keep the split atomic**: separate structural extraction from behavioural changes when possible, so each commit is easy to review and revert.
- **Pair with Smallest Complete Change**: do not split prematurely on a tiny module, and do not use "minimal diff" as an excuse to grow a god file past its breaking point.

## Example
A core workflow module accumulated 60+ functions and over 1,300 lines across 100+ iterative commits because each feature added "just one more handler." Extracting the command-dispatch seam into focused submodules before adding the next capability stopped further growth and cut merge conflicts across parallel branches.
