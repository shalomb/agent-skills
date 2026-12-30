---
name: handoff
description: Compact the current conversation into a handoff document for the next agent, and load one back later. Use when pausing or switching sessions, or with --load to continue work from a previous handoff. Not for cross-agent codebase handoff maps (use codemap-handoff) or session retrospectives (use retro).
metadata:
  disable-model-invocation: "true"
---

# Handoff

> **Base definition:** Inherits from Matt Pocock's handoff skill, cached in ${XDG_CACHE_HOME:-~/.cache}/agent-skills/mattpocock/skills/productivity/handoff/SKILL.md

Read that file first and follow it. If it is missing or stale, refresh the clone with `make sync-upstream` (or `git -C "${XDG_CACHE_HOME:-$HOME/.cache}/agent-skills/mattpocock" pull --ff-only`). The sections below only change or add to it; where they conflict with the base, they win.

## Local Overrides & Biases

- **Location**: never `/tmp`. Handoffs live in `${XDG_CACHE_HOME:-~/.cache}/agent-skills/handoff/<repo>/` (the repo name resolves through git worktrees).
- **Link, don't duplicate**: record the branch, worktree path, HEAD and claimed `todo` ids, and point to specs, ADRs, issues and commits by path or URL.
- **Suggested skills**: end the document with the skills the next agent should load.
- **Never name this `/resume`**: pi's built-in command and `resume-command.ts` own that word.

### Write (default)

Compose the body, then pipe it to the helper, which adds the header and prints the path:

```bash
uv run skills/handoff/scripts/handoff.py write --title "<short title>" --todo <id> --skills "<skill,skill>" <<'BODY'
<body>
BODY
```

### `/handoff --load`

1. Run `uv run skills/handoff/scripts/handoff.py load` to list this repo's handoffs, newest first.
2. Ask which one (default: newest), then run `... load <N|filename>`. The helper prints the document followed by a **Reconcile** block (recorded vs current branch and HEAD, commits since, dirty files).
3. Reconcile against reality: confirm each recorded todo id with `todo`, and tell the user anything that drifted before continuing the work.

## Gotchas

- Never write handoffs to `/tmp` or commit them into the repository; always pipe through `skills/handoff/scripts/handoff.py`.
- Never alias or rename this command to `/resume` (Pi's built-in `/resume` owns that name).
- Always check the **Reconcile** block on `--load` before acting — recorded branch, `HEAD`, or `todo` claims may have moved since the handoff was written.
