[← ADRs](README.md)

# DR-ADR-005: Tool-neutral feedback ladder

**Status:** Accepted · **Fit check (2026-12-06):** `keep` · **Claims:** C1, C6 · **Spec:** [feedback-ladder.md](../spec/feedback-ladder.md) · **Rules:** 9, 15–18, 27–28

## Context

Slow hooks get skipped, and fast-only checks let defects escape. Naming tools would tie the spec to one stack.

## Decision

In the context of the need for a fast inner loop and a thorough outer loop, we decided to define rungs R0–R5 by budget and properties, a mandatory offline commit gate (R0–R1) and an authoritative merge gate (R0–R4), and neglected a fixed tool chain, to achieve that feedback stays fast and focused, and any stack can bind its own commands, accepting that budgets need tuning per org; ladder health must be measured.
