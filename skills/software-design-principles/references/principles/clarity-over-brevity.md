# Clarity Over Brevity

**Tags:** `Readability`, `Cognitive Load`, `Simplicity`, `Maintainability`
**Related Principles:** [Smallest Complete Change](smallest-complete-change.md) — cut speculative moving parts, not readability; [Principle of Least Surprise](least-surprise.md) — flat, idiomatic steps match reader expectations; [Never-Cut Floor](never-cut-floor.md) — boundary checks and safe error handling stay explicit.
**Related Augmented Coding Patterns:** [Keeping up](https://ai-coding-patterns.dev/obstacles/keeping-up/) *(obstacle)* — AI prioritizes generation speed over human comprehensibility, turning review into the bottleneck; [Noise Cancellation](https://ai-coding-patterns.dev/patterns/noise-cancellation/) — strip filler and bloat to raise signal-to-noise; [Plan for Easy Review](https://ai-coding-patterns.dev/patterns/plan-for-easy-review/) — keep changes concise and readable enough to review in minutes.

## Context/Problem
Pressure to minimize line count or diff size pushes agents and developers to compress syntax instead of complexity. The result is nested ternaries, multi-stage chained expressions, inline regexes, unnamed intermediate values and raw primitives passed across call sites. Fewer lines are produced, but every future reader pays a decoding tax and is more likely to introduce bugs when changing the code.

## Solution/Pattern
Optimize for **the lowest cognitive load to read and safely change in six months**, not the fewest lines of code.

Concrete rules:
- **Flat control flow**: prefer sequential steps and early-return guards over nested ternaries or deeply nested branches.
- **Name non-obvious expressions**: extract any sub-expression whose meaning requires mental tracing into a named intermediate variable or a small pure helper.
- **Parse at the boundary**: convert raw strings, dicts or flags into clear domain shapes once at the entry point instead of repeating ad-hoc checks at every call site.
- **Separate indirection from scaffolding**: ban speculative hooks, single-use interfaces and pass-through wrappers; keep naming, guard clauses and boundary types that make local reasoning effortless.
- **Keep local reasoning intact**: a reader should understand a function top-to-bottom without jumping across four files and without decoding a dense one-liner.

Each phase applies this balance: TDD's REFACTOR step turns compressed green code into flat, named steps; review flags both redundant bloat and golfed expressions that obscure intent.

## Example
A helper computed an eligible discount in one nested ternary chaining three filters and a fallback. Splitting it into three named predicates with an early return added four lines, eliminated a subtle precedence bug on empty inputs, and let a reviewer verify every branch in one scan.
