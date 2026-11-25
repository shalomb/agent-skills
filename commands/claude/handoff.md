---
description: Write a handoff document for the next session, or load one with --load
---

You are tasked with: Write a handoff document for the next session, or load one with --load.

Follow the instructions in the `handoff` skill:
1. Write to ~/.cache/agent-skills/handoff/<repo>/ via skills/handoff/scripts/handoff.py, never /tmp.
2. Link todo ids, branch and worktree; add suggested skills.
3. With --load: list this repo's handoffs newest-first, load one, and reconcile it against git and todo state.

User request:
$ARGUMENTS
