---
name: codebase-design
description: Shared vocabulary for designing deep modules. Use when the user wants to design or improve a module's interface, find deepening opportunities, decide where a seam goes, make code more testable or AI-navigable, or when another skill needs the deep-module vocabulary.
---

# Codebase Design

> **Base definition:** Inherits from Matt Pocock's `codebase-design` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/codebase-design/SKILL.md`. Run `make sync-upstream` to refresh upstream.

Design **deep modules**: a lot of behaviour behind a small interface, placed at a clean seam, testable through that interface. Callers and tests cross the same seam. Read the upstream skill file above for the foundational vocabulary (**Module**, **Interface**, **Implementation**, **Depth**, **Seam**, **Adapter**, **Leverage**, **Locality**) and the deep-vs-shallow principles.

## Local Overrides & Biases

### 1. Test-First Seam Verification (TDD & ACP)
- Never create or modify interfaces/seams without writing a characterisation or unit test first.
- Integrate with `test-driven-development` and `farley-tdd`: the interface is the test surface. If you need to test *past* the interface, the module is the wrong shape.
- Every seam change must follow the Atomic Commit Protocol (ACP) with conventional commits and GPG signing.

### 2. Modern Tooling Overrides
- When inspecting or refactoring module boundaries across the codebase, always use modern CLI replacements: `rg` (not `grep`), `fd` (not `find`), and `sg` / ast-grep for structural refactoring.

### 3. Upstream References
For detailed dependency deepening or exploring alternative interfaces, refer to the upstream docs:
- **Deepening a cluster**: `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/codebase-design/DEEPENING.md`
- **Exploring alternatives (Design it Twice)**: `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/codebase-design/DESIGN-IT-TWICE.md`

