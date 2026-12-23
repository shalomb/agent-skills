# Software Design Principles Catalogue

This index acts as a quick reference registry for all software design principles. To dive deeper into a principle, read its dedicated markdown file.

- **[DWIM (Do What I Mean)](principles/dwim.md)**: Modules should anticipate user intent and automatically handle boilerplate configuration internally to ensure a "pit of success".
- **[Principle of Least Surprise](principles/least-surprise.md)**: System behavior, interfaces, and defaults should align with standard conventions and natural user expectations.
- **[Principle of Least Privilege](principles/least-privilege.md)**: Components and users should be granted only the absolute minimum permissions needed to perform their intended function.
- **[Commensurate Scaling](principles/commensurate-scaling.md)**: As demand increases by an order of magnitude N, the resources, costs, and efforts to handle it should not exceed N. This is achieved via statelessness, sharding, caching, and horizontal scaling.
- **[Least-Resistance Defaults](principles/least-resistance-defaults.md)**: Pre-select the most likely choice with its reason, so the cheapest action accepts it and effort goes only where the person disagrees.
- **[Send the Delta, Not the Document](principles/delta-not-document.md)**: When a reviewed artefact comes back, compute and send only the anchored changes, not the whole document.
- **[Smallest Complete Change](principles/smallest-complete-change.md)**: Understand everything the change must reach, then take the first rung that works: skip it, reuse, stdlib, installed dependency, flat straight-line code, minimal well-structured code.
- **[Clarity Over Brevity](principles/clarity-over-brevity.md)**: Optimize for the lowest cognitive load to read and safely change, using flat control flow, named intermediates and boundary parsing rather than golfed one-liners.
- **[Never-Cut Floor](principles/never-cut-floor.md)**: However small the change, never cut validation at trust boundaries, data-loss handling, security, accessibility or anything the user asked for.
- **[Scope Before Code](principles/scope-before-code.md)**: List everything a change reaches and could break before writing it; each phase declares or refines that scope so later phases check it instead of rediscovering it.
- **[Declared Load](principles/declared-load.md)**: Write down the expected load early, design to it and no further, and judge every scale finding against it.
- **[Evidence-First](principles/evidence-first.md)**: No failing test, no code; no reproduction, no fix; no concrete case, no review finding.
- **[Marked Shortcuts](principles/marked-shortcuts.md)**: Mark each deliberate shortcut in the code with its limit and upgrade trigger, so deferrals form a greppable ledger instead of forgotten debt.
- **[Declare the Unchecked](principles/declare-the-unchecked.md)**: End every report of work with what was skipped, what was not checked, and any risk, so gaps are visible at a glance.
- **[Split Before Appending](principles/split-before-appending.md)**: When a change lands on a file that has crossed its legibility or hub-coupling ceiling, extract a cohesive deep seam first instead of bolting on another branch.
- **[Consolidate on the Third Copy](principles/consolidate-on-third-copy.md)**: Tolerate one deliberate duplicate while callers may still diverge, but treat the third copy of non-trivial logic as a mandatory decision to consolidate or record the intentional divergence.
- **[Ratchet, Don't Lecture](principles/ratchet-dont-lecture.md)**: Encode mechanically checkable quality rules as diff-only ratchets instead of adding more prompt prose, reserving instructions for judgement calls.

## External Cross-References
Individual principle files include **Related Augmented Coding Patterns** links to corresponding patterns, anti-patterns, and obstacles in [Augmented Coding Patterns](https://ai-coding-patterns.dev/) (Lada Kesseler, Ivett Ördög, and contributors, CC BY 4.0; source: [lexler/augmented-coding-patterns](https://github.com/lexler/augmented-coding-patterns)).
