---
description: Land the current work on main (local merge, or PR once CI is green), push, then clean up its branches and worktrees
---

You are tasked with: Land the current work on main (local merge, or PR once CI is green), push, then clean up its branches and worktrees.

Follow the instructions in the `branch-doctor` skill:
1. Read `git-safety-guardrails` first. Never bypass hooks, never force-push, never touch branches or worktrees that are not part of this work.
2. Pre-flight with `branch-doctor`: working tree clean (commit or ask; never stash silently), commits Conventional/ACP, the repo full test gate green. Stop on red.
3. Choose the road. If the branch has a PR or the repo requires PRs (protected main, PR-based history): push the branch, open or update the PR, wait for CI with `gh pr checks --watch` (time-boxed); green: merge with the repo method and delete the branch; red: stop and report the failing check.
4. Otherwise: `git fetch`, rebase onto `origin/main`, re-run the gate, `git merge --ff-only` into main, `git push origin main`.
5. Verify the remote main contains the branch head and CI on main is not red.
6. Clean up only what this work created, per the cleanup step of `using-git-worktrees`: `git worktree remove` (refuse if dirty), `git branch -d` (refuse if unmerged), delete the remote branch if it remains, `git worktree prune`, `git fetch --prune`; release or close any backlog card held for this work.
7. Report in a few lines: merged sha, road taken (local or PR #n), CI result, what was deleted, anything left and why.
8. Stop and ask instead of guessing on a non-trivial conflict, red or missing CI, an unmerged branch, a dirty worktree, or a GPG signing failure.

User request:
$ARGUMENTS
