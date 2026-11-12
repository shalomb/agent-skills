# Agent Skills - TODO

- [ ] **Create an automated test harness (Eval-Driven Development)**: Build a lightweight Python or Bash script (e.g., `scripts/run-evals.sh` or `scripts/run-evals.py`) to automate skill evaluation as outlined in `docs/how-to/evaluating-skills.md`.
- [x] Layer to-tickets over cached upstream with local issue-tracker preferences <!-- [id: layer-to-tickets-over-cached-upstream] [prio: P2] [created: 2026-11-12T17:40:17Z] [done: 2026-11-12T17:41Z] [commit: c7b07be] -->
- [x] Layer wizard over cached upstream with local CLI patterns <!-- [id: layer-wizard-over-cached-upstream] [prio: P2] [created: 2026-11-12T17:40:21Z] [done: 2026-11-12T17:42Z] [commit: e6c9118] -->
- [x] Layer teach over cached upstream with local pedagogical biases <!-- [id: layer-teach-over-cached-upstream] [prio: P2] [created: 2026-11-12T17:40:21Z] [done: 2026-11-12T17:43Z] [commit: e7fa9fa] -->
- [x] Update documentation and Makefile install hooks for upstream cache sync <!-- [id: update-documentation-and-makefile-instal] [prio: P2] [created: 2026-11-12T17:40:21Z] [done: 2026-11-12T17:44Z] [commit: cf9bf6c] -->
  - The script should read `evals/evals.json` from a skill directory.
  - Spin up an isolated sub-agent headlessly (via `pi` or `claude`), pass it the test prompt, and record token usage/duration into `timing.json`.
  - Run an LLM verification step against defined assertions to produce `grading.json` and `benchmark.json`.
