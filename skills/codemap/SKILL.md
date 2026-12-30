---
name: codemap
description: Analyze codebase structure, dependencies, changes, and multi-agent handoffs using codemap. Use this skill as the primary entry point when a task requires understanding project architecture, mapping dependencies, tracing logic, or generating cross-agent handoff artifacts. Always trigger this first when exploring unfamiliar code or when codemap output indicates noisy configurations.
---

# Codemap

Gives instant architectural context: project tree, dependency flow, hub detection, diff, intent classification, and multi-agent handoff.

## Commands

```bash
codemap .                       # Project tree with file counts and top files
codemap --deps .                # Dependency flow + hub files (requires ast-grep)
codemap --diff                  # Changes vs main branch
codemap --diff --ref <branch>   # Changes vs specific branch
codemap --importers <file>      # Who imports this file? Is it a hub?
codemap handoff .               # Build + save cross-agent handoff artifact
codemap handoff --latest .      # Read latest saved handoff
codemap skill list              # Show available skills
codemap skill show <name>       # Load full skill instructions
codemap config show             # Show current project config
codemap context --compact       # Minimal JSON context envelope
```

## First-Use Setup

Before deeper analysis in a new repo:
1. Run `codemap .` — if output is noisy or config is missing, run `codemap skill show config-setup` first
2. Run `codemap --deps .` — dependency graph and hub files
3. Config is repo memory: once tuned, all future calls benefit automatically

## When to use

| Situation | Command |
|---|---|
| Starting any task | `codemap .` |
| "Where is X?" / "What uses Y?" | `codemap --deps .` |
| About to edit a file | `codemap --importers <file>` |
| "What changed?" / before committing | `codemap --diff` |
| Switching agents / resuming work | `codemap handoff .` |
| Config missing or output noisy | `codemap skill show config-setup` |
| Risk warning in hook output | `codemap skill show <matched-skill>` |

## Hook output

The `prompt-submit` hook fires on every message and emits:

```
<!-- codemap:intent {"category":"refactor","risk":"high",...} -->
<!-- codemap:skills [{"name":"hub-safety","score":5},...] -->
Skills matched: hub-safety, explore — run `codemap skill show <name>` for guidance
```

Skills are pull-based — names are surfaced automatically, full body loaded only when needed.

## References (load on demand)

- Read [references/config-setup.md](references/config-setup.md) when `.codemap/config.json` is missing, boilerplate, or `codemap .` output is overwhelmed by assets/generated/vendor noise.
- Read [references/explore.md](references/explore.md) when onboarding to an unfamiliar subsystem or tracing a feature end-to-end.
- Read [references/hub-safety.md](references/hub-safety.md) before editing any file imported by 3 or more other files (`codemap --importers <file>`).
- Read [references/codemap-api.md](references/codemap-api.md) when using Codemap's MCP tools or HTTP API endpoints.

## Cross-Agent Codebase Handoff

Use `codemap handoff .` (or `--prefix`, `--delta`, `--json`) to write `.codemap/handoff.latest.json`, and `codemap handoff --latest .` / `--detail <file> .` to resume in another agent session. For conversation-level session handoffs, use `handoff`.

## Gotchas

- Never edit a hub file (3+ importers) without checking `codemap --importers <file>` first; run dependent tests, not only the hub's own tests.
- If `codemap .` output is noisy, tune `.codemap/config.json` before running `codemap --deps .`.
