# Lifecycle principles: systematic-debugging

Catalogue principles this skill applies, worded for its phase. Each links to the full principle in the [catalogue](../../software-design-principles/references/index.md).

- [Smallest Complete Change](../../software-design-principles/references/principles/smallest-complete-change.md): fix the root cause once, in the shared code, not in each caller. The fix is the smallest change that removes the cause.
- [Scope Before Code](../../software-design-principles/references/principles/scope-before-code.md): before the fix, find every caller of the faulty code (`rg`, `codemap --importers`). A fix applied in one caller while the shared code stays broken is a symptom fix.
- [Evidence-First](../../software-design-principles/references/principles/evidence-first.md): no reproduction, no fix. Phase 1's "reproduce consistently" is this principle in the debug phase.
- [Declare the Unchecked](../../software-design-principles/references/principles/declare-the-unchecked.md): the fix report names what the reproduction and tests did not cover (platforms, inputs, environments).
