---
name: landing
description: >
  Get a branch ready to merge (/polish), diagnose branch/CI/PR health (/doctor),
  tidy noisy commit history (smart-squash), and land on main then clean up (/land).
  /polish warns early about parallel work on the same files, tidies history and
  runs the gate; nothing leaves the machine. /land picks the road from the repo
  (direct fast-forward for a private repo you own, PR + CI for work and open
  source), pushes, verifies, and deletes only this work's branches and worktrees.
  Use when polishing, checking branch health, squashing noisy commits, or landing
  a branch. Not for code review (use reviewing-adversarially). Triggers on:
  'polish', 'land', 'doctor', 'branch health', 'smart squash', 'tidy this branch',
  'ship it', 'merge this into main and push', 'clean up branches and worktrees'.
---

# Landing: /polish then /land

The objective is an **end state**, not a list of steps. Each run inspects state and does only what is missing, so a
second run reports "already landed" instead of failing.

/land is done when: the remote default branch contains the work (or its PR is merged); no local branch, remote branch,
worktree or open PR for it remains; nothing else was touched; a receipt says so. Backlog cards are settled earlier, by
/polish.

Facts and deletions come from code, never from memory:

```bash
L="uv run -q {SKILLS_DIR}/landing/scripts/land.py"
$L overlap            # other unmerged branches/worktrees/open PRs touching this branch's files
$L plan [target]      # branch, worktree, main checkout, ahead/behind, landed?, route + why, safe cleanup, blocked, preflight
$L cleanup [target]   # dry run: the exact deletions
$L cleanup --apply    # only when landed and clean; runs from the main checkout; -D only if a merged PR had every commit
```

`target` is tried as a worktree directory name, a branch, a PR number (`7` or `#7`), then a PR URL; without it, the
current branch. An ambiguous name, a PR from a fork or a PR of another repo is an error: show it and ask, do not guess.

**Preflight checks** are the user's own reasons to refuse a branch. `plan` (never `cleanup`) runs every executable in
`$LANDING_PREFLIGHT_DIR`, else `${XDG_CONFIG_HOME:-~/.config}/landing/preflight.d`, never one inside the repo, in name
order (dotfiles, subdirectories and non-executables are skipped). Each gets `{"branch", "base", "worktree", "repo"}` of
the target as JSON on stdin (`branch` and `worktree` may be null), runs in the worktree (else `repo`), prints
`{"blocked": [...], "warnings": [...]}` and exits 0 within 30 s. Anything else blocks, as does a dangling symlink.
`preflight.status` is `passed`, `blocked`, `none` (no checks installed) or `skipped` (nothing to land).

Read `git-safety-guardrails` first. Never bypass hooks, never force-push a shared branch, never stash silently.
Calling the command is the user's authority to push and delete for this run only; never run them because work "looks
done". Phrases like "ship it" suggest the command; they do not run it.

## /polish: ready to merge, nothing leaves the machine

1. `$L overlap`. Report each overlapping branch, worktree and PR with its shared files **before** touching history,
   plus backlog cards claimed by others in the same area (`todo list`). Warn, do not stop. If local default is ahead
   of origin, say so (it is landing work too).
2. Tidy history with `scripts/smart_squash.py` (read [references/smart-squash.md](references/smart-squash.md) when folding noisy WIP/lint/fixup commits into anchors — always `plan` first, never rewrite in place). Fold every commit in
   `$L plan`'s `fold` list (fixup!/squash!/amend! or WIP subjects) into the commit it fixes; `fold` must be empty
   before you say ready. Keep the history as is only when it is already clean.
3. `git fetch` and rebase onto `origin/<default>`. Conflicts outside files this branch created: stop and ask.
4. Run the repo's full gate (`just test`, `make test`, ...) and the 5-point branch health check (`uv run {SKILLS_DIR}/landing/scripts/doctor.py`; read [references/branch-doctor.md](references/branch-doctor.md) when running `/doctor` standalone or auditing PR templates/CI).
5. Goals (only where the repo has them): an open `/goal` whose done_check is green: say "run `/goal done`"; red:
   blocking. A stale vision approval: warn with the hash.
6. Where the repo has a backlog, once the gate and goals pass: mark a card done (`todo done <id> --commit <sha>`) only
   when its criteria are met, and release the unfinished ones this work claimed.
7. `$L plan`, after the cards are settled: print `preflight.warnings`; each reason in `preflight.blocked` blocks.
8. Say `ready for /land` or list what blocks it.

## /land [target] [wait=5m | wait=<duration> | wait=<HH:MM> | wait=forever]

0. With a `target`, pass it to every `plan` and `cleanup` call, and do the rebase, gate and push in the `worktree` that
   `plan` prints, not in the current directory. If `worktree` is null and the work is not `landed`, create one first
   (`using-git-worktrees`); cleanup removes it with the branch.
1. `$L plan`; print the plan (road and why, what will be pushed, what will be deleted). `status: nothing to land`
   (on the default branch, nothing ahead, clean): print "nothing to land" and the last landed commit
   (`git log -1 --oneline`), then stop. Do not ask what to do. If `landed`, skip to cleanup.
   If `blocked` (dirty tree), stop. Run /polish's step 5 checks; a red goal check blocks.
   Print `preflight.warnings`. `preflight.status: blocked`: print each reason and stop; do not push, merge or open a PR.
   The user resolves the reasons; do not work around them (no unlinking cards, no dropping goals, no emptying the check
   folder). `none`: say in the plan and in the receipt that no checks are installed.
2. Road by `route`:
   - `direct`: rebase onto `origin/<default>` if behind, re-run the gate, then from the main checkout
     `git merge --ff-only <branch>` and `git push origin <default>`. If `main_checkout` is null (a bare repo without a
     worktree for the default branch), `git push origin <branch>:<default>` instead; never force it. On the default branch already: gate, push.
   - `pr`: push the branch, `gh pr create --fill` or update the open PR; wait for CI with
     `timeout <wait> gh pr checks --watch` (default 5m; a clock time becomes the seconds until it; `forever` runs the
     wait with `bg_run` and resumes on its notification). Green: `gh pr merge` with the repo's allowed method
     (rebase > squash > merge; `gh repo view --json rebaseMergeAllowed,squashMergeAllowed`). Red: name the failing
     check and stop; leave everything in place. Timed out: report `pending` and stop; re-running /land resumes.
   - `unknown`: ask which road; do not guess.

   After a rebase or a wait, re-run `$L plan` right before the push or merge and apply step 1's preflight rule again.
3. `$L plan` again: `landed` must be true.
4. `$L cleanup --apply`, then `cd` to the printed main checkout.
5. Receipt, a few lines: merged sha, road (direct / PR #n), CI result, deleted (worktree, branch, remote branch),
   anything left and why (goal still open, vision approval stale, overlaps seen by /polish).

Stop and ask on: a non-trivial conflict, red or never-starting CI, `route: unknown`, an unmerged branch, a dirty
worktree, a GPG signing failure.
