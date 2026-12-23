# Lifecycle principles: verification-before-completion

Catalogue principles this skill applies, worded for its phase. Each links to the full principle in the [catalogue](../../software-design-principles/references/index.md).

- [Never-Cut Floor](../../software-design-principles/references/principles/never-cut-floor.md): before claiming done, confirm the floor holds for what you changed: boundary validation, data-loss handling, security and accessibility still have evidence.
- [Scope Before Code](../../software-design-principles/references/principles/scope-before-code.md): confirm every place in the declared scope was updated and its tests ran, not just the files you edited.
- [Marked Shortcuts](../../software-design-principles/references/principles/marked-shortcuts.md): no new shortcut leaves unmarked, and every new marker names its upgrade trigger.
- [Declare the Unchecked](../../software-design-principles/references/principles/declare-the-unchecked.md): every completion claim ends with one or two lines: what was skipped, what was not checked, and any risk. "Not checked: none" when nothing was.
- [Ratchet, Don't Lecture](../../software-design-principles/references/principles/ratchet-dont-lecture.md): run the repository's automated quality ratchets (linters, AST checks, structural tests) alongside unit tests before claiming done, and name any rule that has no automated check yet.
