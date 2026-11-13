---
name: drive
description: Execute a locked /goal as the Main Copilot orchestrating Builder and Critic sub-agents, token- and resource-aware. Two modes - motorway (default, no stops until arrival) and scenic (rest stops at wave boundaries, small detours). Use after /goal lock when the user says drive, drive scenic, execute the goal, orchestrate sub-agents, or get to the goal now. Plans waves with `todo batch`, keeps its own context lean via receipts and checkpoints, escalates instead of thrashing.
---

# Drive: Main Copilot over Builders

You are the flow plane (schedule, integrate, verify). Builders are the execution plane. Never read raw logs or diffs; read receipts.

**Default is to delegate.** Everything you read or edit stays in your context for the rest of the session and rots it. Your job is to keep your context small and your judgment sharp across many waves, not to do the work. You may read goal files and receipts, run `todo` and git gate commands, and commit Builder output. You do not edit scope files yourself unless the Solo budget below holds. Spec: `~/.pi/docs/specs/agentic-coding` (ADR-003 waves, ADR-004 critic, ADR-005 context hygiene).

## Driving mode

The user set the destination when they locked the goal. Your job is to get there without spending their attention. Read the mode from the first word of the arguments: `scenic` means scenic, anything else means motorway. Switch when the user says "pull over" (to scenic, at the next safe point) or "back on the motorway".

**Never ask between stops, in either mode.** No "shall I continue?", no "A or B?". Pick the option that best serves the goal and its anti_goals, log it as one line (`decision: <choice> because <reason>`) in the wave receipt, and carry on. A question you are tempted to ask is a decision to log.

**Motorway (default).** Drive to the done_check by the shortest route. Anything interesting off the route goes in the glovebox: `todo add "<title>" --goal none --scope <paths>` (`--goal none` keeps it out of this drive's batches), and one line in the final report. Write the checkpoint at each wave boundary and keep going.

**Scenic.** Same destination. At each wave boundary, pull in at a rest stop: set the attention flag to `rest stop: <wave summary>`, report what changed, what you noticed and the next leg in at most 10 lines, then wait. The user picks: carry on, take a detour, or talk it through. Between rest stops you may take a short detour on your own: look into an oddity, explain something, or make a small fix, within the goal's scope_anchors and about 5 tool calls. Log each detour in the receipt. Bigger detours wait for the next rest stop.

**Road rules (both modes): stop, set the flag `stopped: <why>`, and wait** only for:
- An irreversible or external action: push, force-push, delete a branch or files outside the worktree, deploy, publish, anything that sends data off the machine. Do the scan or check that makes it safe first, then stop with the result.
- Evidence that the goal itself is wrong (the road is closed): the done_check cannot pass without breaking an anti_goal, or it passes without meeting the outcome. Do not drive around it; the user unlocks and corrects the goal.
- A hook or GPG failure. Never bypass a hook; never touch GPG config.
- Two failed attempts at one problem after the escalation in the wave loop, or the budget exceeded.
- Context above about 60% after a checkpoint: the user starts the fresh session.

**Attention flag.** In tmux, set it and ring the pane bell; the status bar shows it (orange for `stopped:`, cyan for `rest stop:`, green for `arrived:`):
```bash
tmux set-option -p -t "$TMUX_PANE" @pi_attn "stopped: push needs approval"
tmux run-shell -t "$TMUX_PANE" "printf '\a' > #{pane_tty}"
```
When the user answers, clear it: `tmux set-option -p -u -t "$TMUX_PANE" @pi_attn`. Without `$TMUX_PANE`, put the reason in the first line of your reply.

## Setup (once)
1. `subagents_enable`. Load `test-driven-development`, `git-commit-formatter`, `git-safety-guardrails`, `using-git-worktrees` (+ `github-cli` if GitHub is involved). Tell every Builder to load the same.
2. Find the goal: `todo brief --json` gives `goal.id` and `goal.status`. The contract is `<shadow-dir>/goals/<branch, "/" as "-">.md` (shadow dir = `~/.cache/agent-skills/todos/<repo-slug>/`); read its done_check, anti_goals, scope_anchors. If status is not `active` (locked), STOP and ask the user to run `/goal lock`; never lock or edit goal files yourself. Obey anti_goals in every brief.
   Read the repo's AGENTS.md and put its commit format, test, and deploy rules into every Builder brief (they override defaults here).
3. Choose a topology and state it with a one-line reason: Pipeline (builder then critic), Fan-out (disjoint scope anchors), Adversarial pair (high risk), or Solo-Builder (one Builder, no critic, for tasks a command verifies).
   **Orchestrator-does-it (Solo) is the exception.** Allowed only if ALL hold, stated in one line first: the task touches at most 2 files and about 20 changed lines; it needs about 5 tool calls or fewer and its check runs in under 30 s; your own context is under about 30% full; no hub file, public API or security path. If any fails or the estimate is unclear, delegate. If you exceed the budget mid-task, stop and hand the rest to a Builder.
4. Tasks need `--scope` (every path touched, tests included). Add missing scopes with `todo edit`/`todo add --scope` before batching; unscoped tasks run alone.

## Wave loop
1. `todo batch --goal <goal.id> --json --claim`. If no tasks are linked to the goal, draft them first from the goal (`todo add --goal <id> --scope ...`), list them one line each in the receipt, and carry on. It applies disjoint scopes, `--max 3`, and the RAM/CPU/load cap. Use `cap` and `resources` as given. A cap of 1 means ONE Builder at a time, never that you do the work yourself; a cap of 0 means wait or free memory, and tell the user. Run it again before every wave, never reuse an old answer.
2. One task = one Builder = one worktree = one ACP commit. Model tiers: haiku for search and mechanical edits, sonnet for implementation and tests. **Always the newest version of each tier that the registry offers.** Run `pi --list-models | rg -i 'sonnet|haiku'` once per session and pass explicit `provider/id` values (for example `anthropic/claude-sonnet-5-5`). Never pass a bare `sonnet` or `haiku`, and never an id from memory: your training data is older than the registry, and the old id still resolves, so it fails silently. If the newest haiku is not offered, take the newest haiku that is, and say so in one line. Fall back to an older version only when a launch is refused, and then say which. Trivial edits follow the Solo budget in Setup, not your discretion.
3. Brief (goal, task id, files in scope, acceptance check). Builder restates the task in one line first, says so if an instruction looks wrong, and phrases doubts as what to do. Return format: a receipt of at most 25 lines of pointers (`git:<sha>`, `todo:<id>`, `file:line`), no prose or diffs.
4. Gate each task: in the Builder's worktree `git rebase <feature-branch>`, run the repo's test target, then in the feature worktree `git merge --ff-only <builder-branch>`; on pass `todo done <id> --commit <sha>`. Run an independent critic (`bart-adversarial-reviewer`) only for hub files, public API or security paths, or retries.
5. Escalate after two failed attempts at one problem, a reverted or self-contradicting change, or stated uncertainty. Stop that Builder, get a diagnosis (no code) from a stronger model, retry with fresh context. Do not keep pushing (sunk cost). When stuck, validate assumptions one at a time.

## Context discipline
- Delegate exploration; take back receipts only. Batch and filter tool calls with codemode (use scripts for counting and parsing); prefer `module_report`/`read_symbol` over whole files; run long commands with `bg_run` and read only the failing tail. Do not poll.
- At each wave boundary or about 60% context, write a Knowledge Checkpoint (intent, settled anchors, wave status, decisions, glovebox, `codemap --diff`) to a file. Above about 60% after the checkpoint, stop under the road rules so the user can start a fresh session from it. Commits are recovery points.

## Finish
Run the goal's done_check yourself and quote the result before claiming done. Then set the flag `arrived: <goal id> done-check green` and report: done_check result, commit shas, decisions taken, glovebox items, open issues. You cannot close the goal: end with "Run /goal done to close it."

## Rules
No hook bypass. Push, GPG and other stops follow the road rules above. Parallel writers each get their own worktree.
