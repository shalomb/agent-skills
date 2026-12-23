# Lifecycle principles: to-tickets

Catalogue principles this skill applies, worded for its phase. Each links to the full principle in the [catalogue](../../software-design-principles/references/index.md).

- [Smallest Complete Change](../../software-design-principles/references/principles/smallest-complete-change.md): slice to the smallest increment that delivers value end to end. Each ticket names what it deliberately leaves out.
- [Never-Cut Floor](../../software-design-principles/references/principles/never-cut-floor.md): a ticket that touches a trust boundary or stored data carries acceptance criteria for validation, data-loss handling and security, never a follow-up ticket for them.
- [Scope Before Code](../../software-design-principles/references/principles/scope-before-code.md): each ticket declares the files, callers and contracts it reaches. A ticket whose scope cannot be stated is not ready.
- [Declared Load](../../software-design-principles/references/principles/declared-load.md): a ticket whose correctness depends on load states that load in its acceptance criteria, and the limit where its design stops holding.
- [Marked Shortcuts](../../software-design-principles/references/principles/marked-shortcuts.md): shortcut markers in the code are deferred tickets. When planning, collect them with the ledger grep and lift any whose trigger is near into the backlog.
- [Declare the Unchecked](../../software-design-principles/references/principles/declare-the-unchecked.md): state what no ticket in the set covers, so the gap is a decision rather than an omission.
- [Split Before Appending](../../software-design-principles/references/principles/split-before-appending.md): when a ticket lands on a file already past its legibility or hub threshold, include a seam-extraction step or preparatory ticket instead of appending blindly.
- [Consolidate on the Third Copy](../../software-design-principles/references/principles/consolidate-on-third-copy.md): if a ticket would introduce a third copy of non-trivial logic or tooling, include consolidation (or an explicit divergence record) in its scope.
