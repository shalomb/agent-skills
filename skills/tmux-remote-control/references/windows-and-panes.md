# Creating Windows and Panes

**Every window you create MUST be named** with a very terse label (`-n`).  Unnamed windows show up as bare numbers (`3:bash`), and the user then has to hunt through them to find the one an agent opened.

```bash
# 1. First call creates nothing. It asks "Must you?", prints a one-time code and exits 3.
tmux-window.sh new tf-plan
# 2. Still need it? Repeat with the code and a real reason (4+ words). Prints the target.
tmux-window.sh new tf-plan --confirm 3fa9c1 --reason "plan runs 20 minutes and must outlive this command"
```

The same flow applies to `split NAME [-h] [-l SIZE] [-t TARGET]`. Asking again for a name you already made returns its target at once, with no challenge. The code works once, for that exact request, for 5 minutes, and a wrong code spends it. Before you confirm, check that `tmux-exec.sh` in your own pane or an idle pane from `tmux-list.sh` would not do.

Other commands: `tmux-window.sh ls` (only what you created), `rename TARGET NAME`, `close TARGET|NAME`. Windows you did not create, and your own pane, are refused.

- **Name**: 1-2 words, lowercase, hyphenated, at most ~10 chars, describing the *purpose*, not the tool — `tf-plan`, `gdb`, `api-logs`, `repl`, `tests`.  Not `window`, `new`, `agent`, `bash`, or a number.
- **Detached** by default, so the user's focus stays where it is.
- **Use the printed target** for later `tmux-exec.sh` / `tmux-read.sh` calls.
- Reuse an existing window of the same name (check `tmux-list.sh`) rather than opening a duplicate.
- If you split an existing window instead, never rename the user's windows; only name ones you created.
- Close what you created when done (`tmux-window.sh close NAME`), unless the user wants it kept.
- By default the script acts on the session your own pane belongs to. To work in a session on another tmux server, pass both the socket and the session: `tmux-window.sh -S /tmp/tmux-$UID/default -s code new NAME`. Ownership is recorded as `foreign:<your pane>`, and `split` is refused, because it needs your own window. The one-time-code challenge still applies.
