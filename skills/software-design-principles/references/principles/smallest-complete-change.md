# Smallest Complete Change

**Tags:** `Simplicity`, `YAGNI`, `Reuse`, `Refactoring`
**Related Principles:** [DWIM](dwim.md) — the small change still handles the boilerplate for the user; [Principle of Least Surprise](least-surprise.md) — reuse the codebase's own patterns so the change looks like its neighbours; [Never-Cut Floor](never-cut-floor.md) — what "complete" must always include.

## Context/Problem
Agents and developers solve a request by writing new code: a new class, a new dependency, a new option, a hand-built version of something the platform already does. Each extra line must be read, tested, secured and maintained. The opposite failure is a change that is small because it is unfinished: callers, tests or config it breaks are left behind.

## Solution/Pattern
Understand the problem and everything the change must reach first. Then take the **first** option on this ladder that fully works:

1. **Does it need to exist?** Drop features, options and flexibility nobody asked for, and name what you dropped.
2. **Already in this codebase?** Reuse the helper, component or pattern the way the surrounding code does.
3. **Standard library or platform feature?** Use it, unless the codebase has its own equivalent.
4. **Already-installed dependency?** Use it. Never add a dependency for a few lines.
5. **One line a reader understands at a glance?** Write the line. A one-liner that needs decoding is not short.
6. **Otherwise** write the minimum new code that works.

Rules that keep it honest:
- Be lazy about the solution, never about the change: finish every caller, test and fixture it touches.
- No abstraction, wrapper, option or config "for later". Deletion beats addition.
- Keep the structure the codebase already has. Between options of equal size, pick the one correct on edge cases.
- Small never means going below the [Never-Cut Floor](never-cut-floor.md).

Each phase applies the ladder at its own scale: discovery asks whether the feature must exist; specification keeps the fewest examples that pin the rule; planning slices to the smallest useful increment; TDD's green step is the ladder applied to one failing test; debugging fixes the root cause once in shared code; review flags code that should not exist.

## Example
Asked for a date picker, an agent proposed adding a calendar library (or hand-building a 300-line widget). The repo already had an `Input` component, and every browser ships a native date input. Rungs 2 and 3 gave a ten-line change: the house `Input` with `type="date"`.

*Adapted from the "ponytail" prompt by Dietrich Gebert (MIT), rewritten for this catalogue.*
