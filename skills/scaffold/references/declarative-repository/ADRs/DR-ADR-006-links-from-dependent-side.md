[← ADRs](README.md)

# DR-ADR-006: Write links once, from the dependent side

**Status:** Accepted · **Fit check (2026-12-06):** `keep` · **Claims:** C1, C6 · **Spec:** [trace-model.md](../spec/trace-model.md#links) · **Rules:** 10–13, 21, 29

## Context

Hand-written links in both directions drift apart. Paths in code comments break when files move.

## Decision

In the context of the need for discovery in both directions (zoom in, zoom out), we decided to write each link once, from the dependent artifact; use IDs in code and relative links in docs; generate backlinks, and neglected two-way hand-maintained links, to achieve that links stay correct and IDs act as stable anchors, accepting that you need a tool that generates backlinks and `traces.mmd`.
