[← ADRs](README.md)

# ADR-001: Fix knowledge planes, map code roles

**Status:** Accepted · **Spec:** [topology.md](../spec/topology.md) · **Rules:** 6

## Context

Fixed `src/` and `tests/` paths clash with Go, Rust, Terraform and other stack idioms, and fight what agents already know.

## Decision

In the context of the need to support any stack, we decided to fix only stack-neutral knowledge planes (`product/`, `architecture/`, root files) and treat code-side planes as roles bound by a plane map, and neglected imposing one universal layout, to achieve that agents use idiomatic layouts and every repo still has the same knowledge planes, accepting that each repo must declare a plane map.
