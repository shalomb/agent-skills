[← ADRs](README.md)

# DR-ADR-002: Bias by delta

**Status:** Accepted · **Fit check (2026-12-06):** `keep` · **Claims:** C6, C7 · **Spec:** [topology.md](../spec/topology.md#bias-by-delta) · **Rules:** 7

## Context

Restating industry practice bloats context (*Excess Verbosity*). Leaving local quirks unstated causes *Silent Misalignment*.

## Decision

In the context of agents that already know industry idiom, we decided to default to idiom and write down only org and local deltas, each with an ADR, and neglected full local style guides, to achieve that agents move fast and local constraints stay explicit, accepting that you need a stack baseline to detect undeclared deviations (OQ-4).
