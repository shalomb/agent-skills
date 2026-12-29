---
name: research
description: Investigate a question against high-trust primary sources in a background agent and capture cited findings as a Markdown file in the repo. Use when the user wants a topic researched, official docs or API facts gathered, or reading legwork delegated to a fresh-context agent. Not for searching local disk, GitHub, and Jira for an existing file or ticket (use cross-source-search) or quick one-shot web lookups (use native-web-search).
---

# Research

> **Base definition:** Inherits from Matt Pocock's `research` skill, cached in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/engineering/research/SKILL.md`.

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Background delegation**: use the active harness's native background subagent with a fresh context window (or a headless sub-agent such as `pi-sub-agent`, `agy-sub-agent`, or `claude-sub-agent`) so the main thread keeps working while it reads.
- **Primary sources first**: follow every claim back to official docs, specs, release notes, source code, or first-party APIs, and cite canonical URLs, file paths, or commit SHAs. If the agent lacks built-in web access, use `native-web-search` (`search.mjs`) to locate the primary source, then read the primary source directly.
- **Where to save**: match the target repo's existing research/notes convention (`docs/research/`, `docs/notes/`, etc.). If the repo has no such convention and the notes are exploratory rather than tracked repo documentation, write to `${XDG_CACHE_HOME:-~/.cache}/agent-skills/research/<repo>/<topic>.md` and report the exact path instead of polluting the working tree.
- **Evidence discipline**: distinguish directly observed facts from inferences, and flag inaccessible, paywalled, or conflicting primary sources explicitly.

## Gotchas

- Blog posts, tutorials, and Q&A threads quoting docs are secondary sources — follow their links to the owning spec, changelog, or source file.
- Do not commit research notes into a repo unless the user asked for them in-repo or the repo already maintains a tracked research folder.
