---
description: "Land the current work on main (direct fast-forward for private repos you own, PR once CI is green otherwise), push, then delete only its branches and worktrees. Arguments: [worktree|branch|PR number|PR URL] [wait=5m|<duration>|<HH:MM>|forever]"
---

You are tasked with: Land the current work on main (direct fast-forward for private repos you own, PR once CI is green otherwise), push, then delete only its branches and worktrees. Arguments: [worktree|branch|PR number|PR URL] [wait=5m|<duration>|<HH:MM>|forever].

Follow the instructions in the `landing` skill:
1. Follow the /land section of the `landing` skill.
2. If the user names a worktree, branch or PR, pass it as the target of every `land.py plan` and `cleanup` call.
3. Take facts from `land.py plan` and deletions from `land.py cleanup --apply`; never from memory.
4. If `plan` reports `preflight.status: blocked`, print each reason and stop: no push, merge or PR, and no working around the check.
5. End with the receipt: merged sha, road, CI result, what was deleted, what was left and why.

User request:
$ARGUMENTS
