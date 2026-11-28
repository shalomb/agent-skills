# Lifecycle principles: bart-adversarial-reviewer

Catalogue principles this skill applies, worded for its phase. Each links to the full principle in the [catalogue](../../software-design-principles/references/index.md).

- [Smallest Complete Change](../../software-design-principles/references/principles/smallest-complete-change.md): *Lean*: flag code that should not exist or could be smaller: dead code, unused options, an abstraction with one implementation, a helper the repo already has (name its path), a new dependency for a few lines.
- [Never-Cut Floor](../../software-design-principles/references/principles/never-cut-floor.md): *Must fix*: any breach of the floor (missing boundary validation, swallowed write errors, a security hole, lost accessibility, a dropped user requirement), however small the diff.
- [Scope Before Code](../../software-design-principles/references/principles/scope-before-code.md): *Scope*: read the callers of every changed function, not only the diff. Check the change stayed inside its declared scope (ticket, spec) and reached all of it.
- [Declared Load](../../software-design-principles/references/principles/declared-load.md): *Scale*: find the declared load (spec, README, deploy config) or state the one you assume. Flag check-then-write races, repeated work per process, unbounded growth, a query per item and quadratic work only where that load crosses them.
- [Evidence-First](../../software-design-principles/references/principles/evidence-first.md): *No case, no finding*: every issue names a concrete input or situation that leads to a wrong result, re-checked against the code (the caller exists, the value can be empty). Drop style taste, "consider" and vague worries.
- [Marked Shortcuts](../../software-design-principles/references/principles/marked-shortcuts.md): a marked shortcut that names its limit is a decision, not a finding, unless the declared load already crosses it. An unmarked deliberate shortcut is a finding.
- [Declare the Unchecked](../../software-design-principles/references/principles/declare-the-unchecked.md): the verdict ends with a `Not checked:` line naming what mattered but could not be read or run.
