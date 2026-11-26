# End state

Intent: Proxy and /prove work is finished, proven and merge-ready on develop

Approved: 2026-11-26 e16e14164dd09074

## Key results

- **KR-1.1** An eval harness reads a skill's evals.json and dry-runs with_skill and without_skill — check: `test -f tools/run-evals.py && uv run tools/run-evals.py --skill skills/todo-navigator --dry-run | rg -q without_skill`
- **KR-1.2** CI runs make test with CI=1 so the drift guard fails instead of skipping — check: `rg -q 'make test' .github/workflows`
- **KR-1.3** /handoff is tested through the command, not only handoff.py — check: `rg -q 'handoff.*via the command' tools/test_proxies.py`
- **KR-1.4** /prove smoke drives a real claim to PROVEN in a prepared repo — check: `cd $HOME/.config/pi-extensions/.worktrees/develop/components/prove-system && rg -q PROVEN scripts/smoke && just smoke`
- **KR-1.5** /prove model tiers are wired through runModel — check: `rg -q runModel $HOME/.config/pi-extensions/.worktrees/develop/components/prove-system/extensions/prove/src/index.ts`

## Anti-goal guards (must stay green)

- **AG-1.1** Nothing is pushed or merged into main by the agent — check: `test "$(git rev-parse main)" = 2a9851ae00766df4cf92c921619eb07f24e62966`
