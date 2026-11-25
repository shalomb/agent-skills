[← ADRs](README.md)

# ADR-003: Use `catalog-info.yaml` as the repo manifest

**Status:** Accepted · **Spec:** [ecosystem.md](../spec/ecosystem.md) · **Rules:** 1, 19

## Context

An org needs to discover repos, their owners, their contracts and their compliance level mechanically.

## Decision

In the context of repos as nodes in an org graph, we decided to declare identity, APIs, dependencies, level, plane map and ladder binding in `catalog-info.yaml`, and neglected a custom manifest format, to achieve that it uses a widely known schema and one file feeds the org catalog, accepting that spec-specific fields live in annotations.
