[← ADRs](README.md)

# ADR-004: Gradual compliance levels

**Status:** Accepted · **Spec:** [ecosystem.md](../spec/ecosystem.md#compliance-levels) · **Rules:** all

## Context

All-or-nothing compliance blocks brownfield adoption.

## Decision

In the context of repos at many maturities, we decided to define levels L0 Listed, L1 Declared, L2 Traced and L3 Federated, each a strict superset of the one below, and neglected a single compliance bar, to achieve that repos adopt the spec one level at a time, accepting that an org gate must check the declared level.
