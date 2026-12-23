# Lifecycle principles: design-thinking

Catalogue principles this skill applies, worded for its phase. Each links to the full principle in the [catalogue](../../software-design-principles/references/index.md).

- [Smallest Complete Change](../../software-design-principles/references/principles/smallest-complete-change.md): before exploring a hypothesis, ask whether the feature needs to exist at all. Name what you propose to drop; push back on any part the need does not justify.
- [Never-Cut Floor](../../software-design-principles/references/principles/never-cut-floor.md): name every trust boundary (where users, networks, files or other systems hand you data) and what must never be lost. These become non-negotiable constraints for the handoff.
- [Scope Before Code](../../software-design-principles/references/principles/scope-before-code.md): for each settled decision, name the systems, data and users it touches. This declared scope feeds the handoff and the tickets, so it is not rediscovered in review.
- [Declared Load](../../software-design-principles/references/principles/declared-load.md): state the expected load (users, runs, data volume, concurrent processes) as a settled node before architecture decisions. The Cost & Latency and Concurrency lenses in the stress-test round judge against it.
- [Declare the Unchecked](../../software-design-principles/references/principles/declare-the-unchecked.md): end each round with the assumptions no prototype tested and the questions still open.
- [Ratchet, Don't Lecture](../../software-design-principles/references/principles/ratchet-dont-lecture.md): when a quality or safety constraint can be checked mechanically, specify it as an automated gate or diff ratchet rather than a manual policy.
