---
name: takos-documents-navigator
description: Find and read TakOS controlled documents (SOPs, standards, cloud naming/tagging, DevOps and architecture standards, sourced from Veeva) and the skill authoring/validation docs of the agent-skills repo. Discovers docs live on every call, local clone first, then gh api. Use when asked to apply a TakOS standard or SOP, cite a controlled doc, or author or validate a skill against the spec.
compatibility: Needs python>=3.11 and uv. Falls back to authenticated gh CLI, then the GitHub MCP server, when no local clone exists.
---

# TakOS Documents Navigator

Never rely on a remembered list of documents. The set changes, so discover it on each call.

## Workflow

Run from this skill's directory (`uv run` is optional; the script is stdlib-only):

```bash
S=scripts/takos_docs.py
$S locate                      # which source was resolved: local path or gh
$S search "incident management"   # path, title (local) and content matches
$S list --match tagging        # filter the live file list
$S read sops/SOP-0000380-incident-management.md
$S --target authoring search "frontmatter"   # skills/docs authoring + validation docs
```

Output is JSON (`mode` is `local` or `gh`), except `read`, which prints the document.

1. Start with `read README.md` (the controlled-docs index and read precedence), then the subtree README (`sops`, `cloud`, `devops`, `architecture`).
2. `search` first, `list --match` to browse, then `read`.
3. Cite the path and say which `mode` served it.

## Source resolution

1. **Local clone.** Case-insensitive globs under `$HOME` (`onetakeda*/*` for governance), accepted only if a git remote matches `oneTakeda/takos-governance`. When several clones match, the canonically named one (`takos-governance`, `main`) wins. Override with `TAKOS_GOVERNANCE_DIR` or `AGENT_SKILLS_DIR`.
2. **`gh api`.** One recursive tree call (a directory walk if the tree is truncated), `contents` for reads, and code search as a best-effort content search.
3. **GitHub MCP.** If both fail, the script exits 2 and prints the equivalent `get_file_contents` and `search_code` calls. Run them yourself.

A local clone can be stale: say so and suggest `git -C <where> pull --ff-only` if the answer looks outdated.

## Rules

- Controlled docs are converted from Veeva or SharePoint. Do not hand-edit them. Propose changes upstream.
- Skill authoring targets `shalomb/agent-skills` (`docs/`, `skills/`). Pair it with the `skill-creator` skill and `docs/reference/specification.md`.

## Tests

```bash
uv run --with pytest pytest -q && uvx ruff check . && uvx ruff format --check .
```
