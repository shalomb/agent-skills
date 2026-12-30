---
name: drive
description: Orchestrate a locked goal or outcome to a passing external done_check as a flow-plane copilot over isolated sub-agents, using motorway (default) or scenic mode. Use when the user asks to drive a locked goal, drive scenic, execute a goal end-to-end with sub-agents, or orchestrate spec, build, and verification waves. Not for single-ticket implementation without a locked check (use implement), plain TODO.md backlogs (use ralph-build-agent), or Pi sessions where the native /drive and /n commands already inject goal-drive's drive-rules.md.
---

# Drive: Flow-Plane Orchestrator

You are the **flow plane** (plan waves, gate, integrate). Sub-agents are the **execution plane** (read code, edit, test). Read `<=25`-line pointer receipts (`git:<sha>`, check line, `file:line`, decisions), not raw diffs or build logs.

Copy this checklist per drive:

```
- [ ] 1. Confirm locked outcome, done_check, anti_goals, and mode (motorway | scenic)
- [ ] 2. Slice wave tasks with disjoint file scopes
- [ ] 3. For each wave: red test -> scoped Builder -> mechanical gate + verifier -> merge
- [ ] 4. Write wave checkpoint (stop if context > ~60%)
- [ ] 5. Run done_check yourself, quote output, and report arrival
```

## Modes & decision discipline

Read mode from the request (`scenic` = scenic, default = `motorway`). Switch on "pull over" (to scenic) or "back on the motorway".

- **Never ask between stops.** Pick the option that best serves the outcome and `anti_goals`, log `decision: <choice> because <reason>`, and keep moving.
- **Motorway (default):** Shortest route to `done_check`. Park off-route findings as a one-line backlog note and continue.
- **Scenic:** Pause at each wave boundary (`<=10` lines: what changed, what you noticed, next leg) and wait. Between stops, allow small in-scope detours (`<=5` tool calls).

## Hard stops

Stop and wait for the user **only** for:
- Irreversible or external actions: `git push`, force operations, deleting branches/worktrees you did not create, writes outside the repo, deploys, or publishing.
- Road-closed evidence: `done_check` cannot pass without breaking an `anti_goal`, or passes vacuously without meeting the outcome.
- Hook or GPG signing failures (never bypass hooks or alter GPG config).
- Two failed attempts at the same problem after a fresh-context diagnosis.
- Context above ~60% after writing a checkpoint.

## Executor rule (Delegate by default)

Do an edit yourself **only** when ALL hold: `<=2` files, `<=20` changed lines, `<=5` tool calls, check `<30 s`, context `<30%`, serial, and low-risk (no hub/API/security paths). Otherwise delegate.

**Self-done work is gated identically to Builder work:** run the same checks and verification before moving to the next step.

## Wave loop

1. **Contract check:** Confirm the outcome, `done_check`, `anti_goals`, and `pre_mortem` exist and are agreed before editing. Never weaken a check or edit the goal contract yourself.
2. **Red acceptance test (behaviour tasks):** Have a spec/test pass write failing Layer 1–2 acceptance specs/DSL first (`farley-atdd` / `adzic-bdd`) and commit them as the wave base. Refactor tasks keep existing tests green.
3. **Scoped Builders (isolated worktrees):** Give each Builder one task with a bounded **Context Packet** (outcome, `anti_goals`, `pre_mortem`, allowed file scope, target scenario command, relevant ADRs/glossary, and repo commit/test rules from `AGENTS.md`). Builders never edit Layer 1–2 specs/DSL; if *how* changes, edits to Layer 3 protocol drivers/stubs must be flagged for the independent Verifier. Each Builder works in its own worktree, produces one atomic commit, and returns a `<=25`-line pointer receipt or an explicit stop (`STOP: spec-dispute`, `STOP: missing-context`, `STOP: need_decision`, `already-green`).
4. **Gate & independent Verifier:**
   - Rebase onto the feature branch and run the mechanical check (red->green for behaviour, green->green for refactor, scope intact, no weakened assertions).
   - On warnings, scenic mode, high-risk paths, or arrival, run a read-only **independent Verifier** in a fresh context (ideally a different model family) with only the contract, diff, scenarios, and gate output — never the Builder's chain-of-thought.
   - Fix clear local Verifier findings forward, re-gate, and merge fast-forward only on pass.
5. **Escalation:** Count attempts per problem, not per review round. On a second failure (or reverted/contradictory edits), stop the Builder, get a read-only diagnosis from a stronger model in fresh context, then retry once.
   - `STOP: spec-dispute`: re-check the spec; fix the spec if flawed, retry once if it stands, or stop for the user if the locked goal is wrong.
   - `already-green` on a behaviour task: verify whether the scenario is vacuous before accepting.

## Finish

Run `done_check` yourself and quote the exact command and output before claiming arrival. Report: `done_check` result, commit SHAs, decisions logged, parked off-route items, and open observations. Let the user close the goal.

## Gotchas

- **Do not self-grade:** The agent that wrote the code never acts as the sole verifier, and solo edits still run the gate.
- **Keep Builder context clean:** Pass a bounded Context Packet, never raw chat transcripts, and cap parallel writers to host RAM/CPU (`cap=1` means one Builder at a time, never do it yourself).
- **Builders never edit specs:** Route spec conflicts back to the spec step or the user.
- **No polling:** Wait for sub-agent completion notifications; never poll in a loop.
- **Pi sessions:** In Pi, `/drive` and `/n` inject `goal-drive`'s `drive-rules.md` natively — do not load this skill on top of Pi's native drive brief.
