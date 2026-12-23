# Declare the Unchecked

**Tags:** `Communication`, `Risk`, `Verification`, `Human-in-the-Loop`
**Related Principles:** [Evidence-First](evidence-first.md) — state what has evidence, and declare what has none; [Scope Before Code](scope-before-code.md) — the parts of the declared scope you did not reach; [Smallest Complete Change](smallest-complete-change.md) — name what you deliberately dropped.
**Related Augmented Coding Patterns:** [Flying Blind](https://ai-coding-patterns.dev/anti-patterns/flying-blind/) *(anti-pattern)* — accepting output without knowing what was verified lets bugs accumulate silently; [Looks Good To Me](https://ai-coding-patterns.dev/anti-patterns/looks-good-to-me/) *(anti-pattern)* — compliance-theatre review when reviewers cannot see where scrutiny is needed; [Silent Misalignment](https://ai-coding-patterns.dev/anti-patterns/silent-misalignment/) *(anti-pattern)* — unstated gaps and assumptions compound when uncertainty stays hidden.

## Context/Problem
A report of finished work reads as "all done, all checked". The reader cannot tell what was verified from what was assumed, skipped, or out of reach. Gaps surface later as surprises, and trust in every report drops, including the accurate ones.

## Solution/Pattern
End every report of work (an answer, a design round, a ticket set, a fix, a review, a completion claim) with one or two short lines:

- **Skipped**: what you deliberately left out.
- **Not checked**: what you could not verify, and why.
- **Risk**: anything the reader must know before relying on the result.

If everything was checked, say so in one line ("Not checked: none"). Keep it short: the point is that the reader sees the gaps at a glance, not a disclaimer.

Each phase has its own form: design rounds list open questions and untested assumptions; a ticket set names what no ticket covers; a fix names what the reproduction did not cover; a review ends with a "Not checked" line; a completion claim lists the gaps next to the evidence.

## Example
A fix report ended: "Not checked: the Windows path handling, no Windows runner available. Risk: paths with spaces were tested only on Linux." The reviewer ran the Windows case before merging and found a quoting bug the fix had not touched.

*Adapted from the "ponytail" prompt by Dietrich Gebert (MIT), rewritten for this catalogue.*
