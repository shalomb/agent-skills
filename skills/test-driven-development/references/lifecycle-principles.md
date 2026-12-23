# Lifecycle principles: test-driven-development

Catalogue principles this skill applies, worded for its phase. Each links to the full principle in the [catalogue](../../software-design-principles/references/index.md).

- [Smallest Complete Change](../../software-design-principles/references/principles/smallest-complete-change.md): the GREEN step is this ladder applied to one failing test. Before writing new code, check: does the codebase, the standard library or an installed dependency already do it?
- [Clarity Over Brevity](../../software-design-principles/references/principles/clarity-over-brevity.md): keep GREEN and REFACTOR flat and readable — prefer sequential steps, early returns and named intermediate values over dense one-liners or speculative wrappers.
- [Never-Cut Floor](../../software-design-principles/references/principles/never-cut-floor.md): minimal GREEN code still validates at trust boundaries and handles errors that would lose data. Moved or merged code keeps its checks; write the failing test for them first.
- [Scope Before Code](../../software-design-principles/references/principles/scope-before-code.md): before the first failing test, list what the change reaches: callers, tests, fixtures, config, exports. Run the Codemap Impact Analysis in SKILL.md on every change, not only hub files.
- [Evidence-First](../../software-design-principles/references/principles/evidence-first.md): no failing test, no production code. The Iron Law in SKILL.md is this principle in the build phase.
- [Marked Shortcuts](../../software-design-principles/references/principles/marked-shortcuts.md): when GREEN takes a deliberate shortcut with a known limit, mark it in the code as `shortcut: <limit>, <when to upgrade>`.
- [Split Before Appending](../../software-design-principles/references/principles/split-before-appending.md): during REFACTOR, extract a deep seam when a touched file has crossed its legibility or hub-coupling ceiling rather than bolting on another handler.
- [Consolidate on the Third Copy](../../software-design-principles/references/principles/consolidate-on-third-copy.md): before copying a helper or script a third time, extract a shared seam or record why the copy stays independent.
