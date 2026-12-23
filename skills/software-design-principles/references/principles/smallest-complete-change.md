# Smallest Complete Change

**Tags:** `Simplicity`, `YAGNI`, `Reuse`, `Refactoring`
**Related Principles:** [Clarity Over Brevity](clarity-over-brevity.md) — smallest means fewest moving parts, never golfed or illegible code; [DWIM](dwim.md) — the small change still handles the boilerplate for the user; [Principle of Least Surprise](least-surprise.md) — reuse the codebase's own patterns so the change looks like its neighbours; [Never-Cut Floor](never-cut-floor.md) — what "complete" must always include.
**Related Augmented Coding Patterns:** [Big Chunk Working](https://ai-coding-patterns.dev/anti-patterns/big-chunk-working/) *(anti-pattern)* — shipping large, sweeping AI-generated changes that are hard to understand and review; [Chain of Small Steps](https://ai-coding-patterns.dev/patterns/chain-of-small-steps/) — break complex work into small, independently verifiable increments; [Slice for Review](https://ai-coding-patterns.dev/patterns/slice-for-review/) — split and prune large deliveries into small, coherent, single-purpose changes while deleting unnecessary cruft; [Borrow Behaviors](https://ai-coding-patterns.dev/patterns/borrow-behaviors/) — reuse and adapt an existing solution rather than inventing new machinery from scratch.

## Context/Problem
Agents and developers solve a request by writing new code: a new class, a new dependency, a new option, a hand-built version of something the platform already does. Each extra moving part must be read, tested, secured and maintained. Two opposite failures sit on the other side: a change that is small because it is unfinished (callers, tests or config left broken), or a change that shrinks line count by compressing syntax into clever one-liners that are hard to read.

## Solution/Pattern
Understand the problem and everything the change must reach first. Then take the **first** option on this ladder that fully works:

1. **Does it need to exist?** Drop features, options and flexibility nobody asked for, and name what you dropped.
2. **Already in this codebase?** Reuse the helper, component or pattern the way the surrounding code does.
3. **Standard library or platform feature?** Use it, unless the codebase has its own equivalent.
4. **Already-installed dependency?** Use it. Never add a dependency for a few lines.
5. **Flat, straight-line code without new abstractions?** Write it sequentially with clear names and early returns — skip speculative wrappers and skip golfed one-liners.
6. **Otherwise** write the minimum well-structured code that works.

Rules that keep it honest:
- Minimize moving parts, never completeness or clarity: finish every caller, test and fixture the change touches.
- Cut **speculative and pass-through indirection** (single-use interfaces, unused options/config, wrapper factories "for later"). Keep **semantic scaffolding** (named intermediate values, flat early returns, small boundary types/parsers). Deletion beats unnecessary addition.
- Keep the structure the codebase already has. Between options of equal clarity, pick the one correct on edge cases.
- Small never means going below the [Never-Cut Floor](never-cut-floor.md) or sacrificing [Clarity Over Brevity](clarity-over-brevity.md).

Each phase applies the ladder at its own scale: discovery asks whether the feature must exist; specification keeps the fewest examples that pin the rule; planning slices to the smallest useful increment; TDD's green step is the ladder applied to one failing test; debugging fixes the root cause once in shared code; review flags code that should not exist.

## Example
Asked for a date picker, an agent proposed adding a calendar library (or hand-building a 300-line widget). The repo already had an `Input` component, and every browser ships a native date input. Rungs 2 and 3 gave a ten-line change: the house `Input` with `type="date"`.

*Adapted from the "ponytail" prompt by Dietrich Gebert (MIT), rewritten for this catalogue.*
