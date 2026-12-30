---
name: headless-sub-agent
description: >
  Launch an external coding agent CLI (Antigravity `agy`, Claude Code `claude`,
  GitHub Copilot `copilot`, `pi`, or `kiro-cli`) as a headless sub-agent in a
  tmux pane, stream/monitor its JSONL output, and poll for completion. Use when
  delegating a well-defined coding task to a headless CLI sub-agent with live
  tmux observability. Not for burning down a whole TODO.md backlog across
  parallel worktrees (use agent-mux) or native in-harness subagents. Triggers
  include "run claude agent", "run agy agent", "run copilot agent", "run pi
  agent", "run kiro agent", "delegate to claude/agy/copilot/pi/kiro", or any
  headless tmux sub-agent launch.
---

# Headless Sub-Agent (tmux Launcher & Monitor)

Launch and observe headless CLI coding agents (`agy`, `claude`, `copilot`, `pi`,
`kiro`) in isolated tmux panes with structured JSONL monitoring and polling.

## Choose Your CLI Adapter

| CLI | Reference (read before launching) | Monitor Script | Poll Script |
| :--- | :--- | :--- | :--- |
| **`agy`** (Antigravity / Gemini) | Read [references/agy.md](references/agy.md) when delegating to `agy` | `scripts/agy_monitor.py` | `scripts/agy_poll.py` |
| **`claude`** (Claude Code) | Read [references/claude.md](references/claude.md) when delegating to `claude` | `scripts/claude_monitor.py` | `scripts/claude_poll.py` |
| **`copilot`** (GitHub Copilot CLI) | Read [references/copilot.md](references/copilot.md) and [references/copilot-cli-reference.md](references/copilot-cli-reference.md) when delegating to `copilot` | `scripts/copilot_monitor.py` | `scripts/copilot_poll.py` |
| **`pi`** (pi coding agent) | Read [references/pi.md](references/pi.md) when delegating to `pi` | `scripts/pi_monitor.py` | `scripts/pi_poll.py` |
| **`kiro`** (Kiro CLI) | Read [references/kiro.md](references/kiro.md) when delegating to `kiro-cli` | *(log tailing via `tee`)* | *(pane completion check)* |

## Standard Launch Pattern

1. **Write the prompt to a file** (e.g. `/tmp/<cli>-prompt-<slug>.md`) — never inline complex multi-line prompts directly into tmux `send-keys`.
2. **Isolate the workspace** (use a git worktree via `using-git-worktrees` when editing in parallel).
3. **Launch in a dedicated tmux pane** redirecting stream-JSON/JSONL output to `/tmp/<cli>-output-<slug>.jsonl`, then attach the matching `scripts/<cli>_monitor.py` in a companion pane or foreground wrapper.
4. **Poll for completion** using `scripts/<cli>_poll.py "$TARGET" --interval 30` (or rely on the active harness's background notification instead of manual sleep loops).
5. **Verify the result** in the worktree (`git status`, `git diff`, test suite) before integrating.

## Gotchas

- Never pass raw multi-line prompts through `tmux send-keys` — shell quoting will mangle them; always write to `/tmp/*.md` first.
- Always truncate or use a fresh `/tmp/<cli>-output-<slug>.jsonl` per run so monitors do not replay stale events from an earlier run.
- Check model availability first (e.g., `agy models` for Antigravity) — invalid model IDs fail immediately in headless mode.
- Never disable GPG signing or bypass git hooks in sub-agent prompts (`git-safety-guardrails`).

## Related Skills

- `agent-mux` — Multi-agent wave orchestrator over a `TODO.md` backlog across isolated worktrees.
- `tmux-remote-control` — General interactive tmux pane control for REPLs and debuggers.
- `using-git-worktrees` — Creating isolated worktrees for parallel sub-agent writers.
