# Never-Cut Floor

**Tags:** `Security`, `Reliability`, `Accessibility`, `Simplicity`
**Related Principles:** [Smallest Complete Change](smallest-complete-change.md) — the floor bounds how small a change may get; [Principle of Least Privilege](least-privilege.md) — the security part of the floor.
**Related Augmented Coding Patterns:** [Obedient Contractor](https://ai-coding-patterns.dev/obstacles/obedient-contractor/) *(obstacle)* — happy-path focus leaves edge cases, validation, and implicit safety needs behind in a rush to finish; [Hooks](https://ai-coding-patterns.dev/patterns/hooks/) — enforce non-negotiable checks deterministically at lifecycle boundaries rather than relying on memory; [Lenses](https://ai-coding-patterns.dev/patterns/lenses/) — run dedicated review passes (e.g., error handling, security) so floor invariants are not crowded out by the main goal; [Feedback Flip](https://ai-coding-patterns.dev/patterns/feedback-flip/) — switch from implementing to critically evaluating so quality and safety checks get primary focus.

## Context/Problem
Pressure to keep changes small, fast or cheap cuts the parts that do not show in a demo: input checks, error handling, security, accessibility. Each cut looks like simplicity and saves a few lines. The cost arrives later as an incident, a breach, lost data or an excluded user.

## Solution/Pattern
Some properties sit on a floor that no simplification may go below:

- **Validation at trust boundaries**: anything that enters from users, the network, files or other systems is checked where it enters.
- **Error handling that prevents data loss**: no swallowed errors on writes, writes in a safe order, transactions where partial writes corrupt state.
- **Security**: no injection, no secrets in code, auth enforced, least privilege.
- **Accessibility** of anything a person uses.
- **Anything the user explicitly asked for.**

Code that is moved or merged keeps its validation and error handling. Each phase makes the floor concrete: discovery names the trust boundaries; specification turns edge and abuse cases into examples; planning carries them as acceptance criteria; TDD tests them; review treats a breach as must-fix; completion checks them before claiming done.

## Example
A refactor merged two CSV importers into one shared function to cut duplication. The smaller version dropped one importer's check for malformed rows, so bad rows were stored silently. On the floor, the merged function keeps the stricter check of the two, and a scenario for a malformed row guards it.

*Adapted from the "ponytail" prompt by Dietrich Gebert (MIT), rewritten for this catalogue.*
