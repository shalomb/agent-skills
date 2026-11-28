# Lifecycle principles: adzic-bdd

Catalogue principles this skill applies, worded for its phase. Each links to the full principle in the [catalogue](../../software-design-principles/references/index.md).

- [Smallest Complete Change](../../software-design-principles/references/principles/smallest-complete-change.md): write the fewest examples that pin each rule. A scenario that adds no new rule or boundary is noise.
- [Never-Cut Floor](../../software-design-principles/references/principles/never-cut-floor.md): edge and abuse cases at trust boundaries (malformed input, unauthorised access, partial failure) get their own scenarios, so the floor is executable.
- [Scope Before Code](../../software-design-principles/references/principles/scope-before-code.md): alongside new behaviour, pin the existing behaviour in scope that must not change, so a regression fails a scenario.
- [Declared Load](../../software-design-principles/references/principles/declared-load.md): when load matters to a rule, write it into the example ("given 200 orders arrive in the same second") so the scale requirement is executable.
