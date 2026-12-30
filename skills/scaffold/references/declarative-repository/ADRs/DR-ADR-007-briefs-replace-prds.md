[← ADRs](README.md)

# DR-ADR-007: Briefs replace PRDs

**Status:** Accepted · **Fit check (2026-12-06):** `keep` · **Claims:** C3, C8 · **Amends:** [DR-ADR-001](DR-ADR-001-fix-knowledge-planes-map-code-roles.md) · **Spec:** [topology.md](../spec/topology.md), [trace-model.md](../spec/trace-model.md) · **Rules:** 4, 8, 11, 31

## Context

Change intent is shaped before anyone knows which parts are product (outcome, examples) and which are architecture (constraints, decisions, spikes). Putting it in `product/prds/` or `architecture/rounds/` forces that split too early. PRDs also hold durable behaviour rules in prose, which drift from the scenarios that prove them (*Silent Misalignment*). Agile teams shape work as short briefs, not requirement documents.

## Decision

In the context of change intent that spans product and architecture until the change lands, we decided to add a fixed `briefs/` plane of numbered, status-tracked Brief Records (one change each, immutable once closed), to let a landed brief *settle* scenarios and ADRs, and to keep durable behaviour truth only in the scenarios role, and neglected PRD rules and an in-flight folder that is deleted or archived after merge, to achieve that intent is captured whole while it is shaped, reviewed in the same pull request as the code, and traced by ID without a second hand-written copy of behaviour, accepting that traceability is per change rather than per rule (scenarios carry the detail) and that repos with `product/prds/` migrate under a ratchet (Rule 27).

## Consequences

- Planes are `product/` (vision), `briefs/`, `architecture/` and root files. `product/prds/`, `product/discovery/` and `architecture/rounds/` are retired; rounds and discovery notes live in their brief's folder.
- A brief is to change intent what an ADR is to a decision: short, numbered, status-tracked, superseded rather than edited.
- Private drafting before a brief enters the repo is tooling, out of scope for this spec.
