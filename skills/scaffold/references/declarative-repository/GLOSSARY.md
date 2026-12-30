[← Spec](README.md)

# Glossary

The terms this spec uses. Use these exact words; avoid the listed synonyms.

| Term | Meaning | Avoid |
|---|---|---|
| **Knowledge plane** | A fixed top-level location that is the same in every stack: `product/`, `briefs/`, `architecture/`, root files. | folder, module |
| **Brief** | A numbered record (`BR-012`) of one change's intent: outcome, done signal, constraints, examples, unknowns. Shaped in flight, closed when the change lands. | PRD, spec, story doc, proposal |
| **Brief status** | *shaping*, *landed* or *dropped*. Landed and dropped briefs are never edited. | state, phase |
| **Settle** | What a landed brief does to scenarios and ADRs: they now hold, with the brief's ID. | implement, fulfil |
| **Role** | A code-side responsibility (code, scenarios, tests, fitness, contracts, reference) that each stack places where its idiom puts it. | plane, directory |
| **Plane map** | The binding of each role to paths, declared once in `catalog-info.yaml`. | layout config |
| **Bias by delta** | Write only how the local or org layer differs from industry idiom; each delta has an ADR. | override list |
| **Trace chain** | A typed path of links: *intent* (vision → brief → scenario → test → code) or *constraint* (ADR → fitness check → code). | traceability matrix |
| **ID** | A stable, unique token for an artifact (`ADR-007`, `BR-012`, `<repo>:ADR-007`). Also a semantic anchor. | reference, key |
| **Guard** | A code comment that names the ADR behind code that looks wrong but isn't (*Decision Guards*). | "don't touch" note |
| **Fitness check** | A deterministic check that an ADR invariant holds in the code. | arch test, lint |
| **Rung** | One step of the feedback ladder (R0–R5), defined by budget and properties, not by tool. | phase, stage |
| **Commit gate** | The mandatory, offline, in-budget inner-loop check (R0–R1) on every commit. | pre-commit hook |
| **Merge gate** | The authoritative outer-loop check (R0–R4) on the whole repo before merge. | CI pipeline |
| **Station** | A point where the ladder runs: edit, commit, merge, scheduled. Each has one entry point. | target, job |
| **Ratchet** | A baseline of existing violations that can only shrink; the gate fails only on new ones. | ignore list |
| **Level** | A compliance step, L0 Listed to L3 Federated, declared in `catalog-info.yaml`. | maturity, tier |
| **Ladder health** | The share of failures caught early; target is ≥ 80 % in the first 20 % of run time. | test speed |
