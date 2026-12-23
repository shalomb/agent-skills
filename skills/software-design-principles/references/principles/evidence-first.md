# Evidence-First

**Tags:** `TDD`, `Debugging`, `Code Review`, `Falsifiability`
**Related Principles:** [Scope Before Code](scope-before-code.md) — evidence is gathered over the declared scope; [Declared Load](declared-load.md) — a scale finding's evidence is a case at the declared load; [Marked Shortcuts](marked-shortcuts.md) — a marked shortcut is a decision, not a finding.
**Related Augmented Coding Patterns:** [Unvalidated Leaps](https://ai-coding-patterns.dev/anti-patterns/unvalidated-leaps/) *(anti-pattern)* — building fixes on unverified assumptions instead of checking each step against concrete evidence; [Feedback Loop](https://ai-coding-patterns.dev/patterns/feedback-loop/) — ground iteration in an observable success signal (failing tests, logs, linters) rather than guesswork; [Approved Logs](https://ai-coding-patterns.dev/patterns/approved-logs/) — turn concrete production log evidence directly into a failing regression test before fixing; [Approved Scenarios](https://ai-coding-patterns.dev/patterns/approved-scenarios/) — anchor behaviour in concrete input/output fixtures that are easy to verify.

## Context/Problem
Code is written for behaviour nobody demonstrated was missing, fixes are applied to bugs nobody reproduced, and reviews fill up with "consider" and "might" findings nobody can act on. Each one costs effort and attention, and the plausible-sounding ones are the hardest to reject.

## Solution/Pattern
Every claim to act on needs a concrete case before the action:

| Phase | Without this evidence | No |
|---|---|---|
| Build | A test that fails for the missing behaviour | code |
| Debug | A reproduction that shows the fault | fix |
| Review | A concrete input or situation that leads to a wrong result | finding |

A review finding names that case ("this input leads to this wrong result"), and the reviewer re-reads the lines to confirm it: the caller exists, the value can really be empty, the code really is unused. No case, no finding. Style taste, "consider", and vague worries are not findings.

A deliberate, documented shortcut (for example a [marked shortcut](marked-shortcuts.md) that names its limit) is a decision, not a finding, unless the declared load already crosses its limit.

## Example
A review flagged "possible null dereference" on `user.email`. Re-reading the callers showed the value comes from a non-nullable database column validated at signup, so no case exists and the finding was dropped. A second finding, "an order placed at 00:30 in Berlin is billed to the previous day because the server clock is UTC", named its case and was fixed.

*Adapted from the "ponytail" prompt by Dietrich Gebert (MIT), rewritten for this catalogue.*
