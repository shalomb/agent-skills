---
name: to-tickets
description: Break a plan, spec, or the current conversation into a set of tracer-bullet tickets, each declaring its blocking edges, published to the configured tracker (edges as text in one file per ticket locally, or native blocking links on a real tracker).
metadata:
  disable-model-invocation: "true"
---

# To Tickets

> **Base definition:** Inherits from Matt Pocock's `to-tickets` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/to-tickets/SKILL.md`. Run `make sync-upstream` to refresh upstream.

Break a plan, spec, or conversation into a set of **tickets**: tracer-bullet vertical slices, each declaring the tickets that **block** it. Refer to the cached upstream file for the core process on gathering context, vertical slice criteria, wide-refactor expand-contract sequencing, user review flow, and issue formatting.

## Local Overrides & Biases

### 1. Tracker Integration Preferences
Instead of relying on `/setup-matt-pocock-skills`, integrate directly with the workspace's configured tools:
- **`todo-navigator` (`todo`)**: For local agent execution queues, backlog management, and task cards.
- **`jira-dag` / `jira-command`**: When working against Jira, map blocking edges to Jira link types (`blocks` / `is blocked by`).
- **`github-cli` (`gh`)**: When working with GitHub Issues, use `gh issue create` and apply project labels.

### 2. TDD & Acceptance Criteria Rigor
- Every slice must declare explicit, machine-testable acceptance criteria (BDD-style given/when/then scenarios).
- Enforce the **TDD First** rule: implementing any slice requires a failing automated test before implementation code.

### 3. Atomic Sizing for AI Context Windows
- Ensure each vertical slice is sized to complete fully within a single agent context turn or isolated Git worktree branch (`using-git-worktrees`).

## Lifecycle principles

Catalogue principles this skill applies, worded for its phase.

- [Smallest Complete Change](../software-design-principles/references/principles/smallest-complete-change.md): slice to the smallest increment that delivers value end to end. Each ticket names what it deliberately leaves out.
- [Never-Cut Floor](../software-design-principles/references/principles/never-cut-floor.md): a ticket that touches a trust boundary or stored data carries acceptance criteria for validation, data-loss handling and security, never a follow-up ticket for them.
- [Scope Before Code](../software-design-principles/references/principles/scope-before-code.md): each ticket declares the files, callers and contracts it reaches. A ticket whose scope cannot be stated is not ready.
- [Declared Load](../software-design-principles/references/principles/declared-load.md): a ticket whose correctness depends on load states that load in its acceptance criteria, and the limit where its design stops holding.
- [Marked Shortcuts](../software-design-principles/references/principles/marked-shortcuts.md): shortcut markers in the code are deferred tickets. When planning, collect them with the ledger grep and lift any whose trigger is near into the backlog.
- [Declare the Unchecked](../software-design-principles/references/principles/declare-the-unchecked.md): state what no ticket in the set covers, so the gap is a decision rather than an omission.
