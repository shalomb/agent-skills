---
name: agy-sub-agent
description: Launch Google's Antigravity CLI (`agy`) as a headless sub-agent in a tmux pane, monitor its stream-json JSONL output, and poll for completion. Use when delegating a well-defined task to an Antigravity/Gemini agent with live observability. Replaces gemini-sub-agent (the older Gemini/Antigravity CLI is sunset). Triggers include "run agy agent", "delegate to agy", "delegate to antigravity", "delegate to gemini", "agy sub-agent", "gemini sub-agent", or any request to run agy headlessly and monitor it.
---

# agy Sub-Agent Skill

Launch `agy` (Antigravity CLI) headless in a tmux pane with a live JSONL monitor.
Depends on the `tmux-remote-control` skill for pane interaction.

## When to use

- Delegating a scoped task to an Antigravity agent running autonomously
- Parallel work alongside other sub-agents (claude-sub-agent, copilot-sub-agent, pi-sub-agent)
- Tasks that benefit from Gemini models, or from Claude/GPT-OSS models on your Antigravity plan

## Terms of service: drive `agy` itself

Run the official `agy` binary with its own sign-in. That is how Google intends
it to be used. Never reuse its OAuth tokens from another tool, proxy its backend,
or route another harness's model calls through it: Section 6 of the Antigravity
Additional Terms forbids third-party access via Antigravity OAuth, and Google
suspends accounts for it (one appeal per account). For third-party agents
Google points to an AI Studio or Vertex API key instead.

## Prerequisites

- `agy` on PATH (>= 1.5) and signed in: run `agy` once interactively, or
  `agy acp --login` on a headless/SSH host.
- `agy models` lists the models your account can use.

## Non-interactive invocation

```bash
agy -p="$(cat /tmp/task-prompt.md)" \
  --output-format stream-json \
  --dangerously-skip-permissions \
  --model gemini-4-carbon-medium \
  > /tmp/agy-output.jsonl 2>&1
```

| Flag | Why |
|---|---|
| `-p="..."` | Print mode: one prompt, non-interactive. **The prompt must be attached to the flag**; `agy` does not read a bare `-p` prompt from stdin. `-p="$(cat file)"` also keeps prompts starting with `-` safe |
| `--output-format stream-json` | NDJSON stream for monitoring; completion signalled by the `"event":"result"` line |
| `--dangerously-skip-permissions` | Auto-approve tool calls (init reports `permission_mode: always-proceed`). Without it a headless run stalls on the first permission prompt |
| `--model <id>` | Pick from `agy models` (e.g. `gemini-4-carbon-low/medium/high`, `gemini-4-neon-*`). Omit to use the account default |

Other useful flags (from `agy --help`):

- `--effort low|medium|high|xhigh|max` — reasoning effort
- `--mode plan` — plan-only (good for read-only review); `--mode accept-edits`, `--mode auto`
- `--sandbox` — terminal restrictions enabled
- `--print-timeout 20m` — hard time limit for the turn (default `0` = until done)
- `--add-dir /path` — extra workspace directory (repeatable)
- `--disable-slash-commands` — don't expand `/commands` or skills inside the prompt
- `--conversation <id>` / `-c` — resume a conversation (id is in the `init` line)
- `--json-schema <schema|file>` — enforce structured output on the final result
- `--input-format stream-json` — multi-turn: one NDJSON user message per stdin line

## Output format

Each line is one JSON object keyed by `event` (agy 1.5.x):

```json
{"event":"init","conversation_id":"919b…","init":{"model":"gemini-4-carbon-low","cwd":"/repo","permission_mode":"always-proceed","tools":["run_command","write_to_file", "…"]}}
{"event":"step_update","step_update":{"step_index":2,"state":"ACTIVE","step_type":"tool","tool_name":"write_file","tool_info":{"name":"write_file","parameters":{"Path":"/repo/a.txt"}}}}
{"event":"step_update","step_update":{"step_index":2,"state":"DONE","step_type":"tool","tool_name":"write_file","duration_seconds":0.55,"tool_info":{…}}}
{"event":"step_update","step_update":{"step_index":5,"state":"ACTIVE","step_type":"agent_response","text_delta":"The output is"}}
{"event":"result","result":{"conversation_id":"919b…","status":"SUCCESS","response":"…","duration_seconds":12.3,"num_turns":1,"usage":{"input_tokens":20740,"output_tokens":30,"thinking_tokens":29,"cache_read_tokens":0,"total_tokens":20770}}}
```

- `step_type`: `user_input`, `agent_response` (text in `text_delta`), `tool`, `system_message`.
- Each tool step appears twice (`ACTIVE`, then `DONE`) with the same `step_index`.
- Failure: `result.status` is `"ERROR"` with `result.error`; `agy` exits `1`.
  Startup errors (bad `--model`, not signed in) also print plain text to stderr
  before the result line, so capture with `2>&1`.

Exit codes: `0` success, `1` error (check `result.error`).

## Workflow

### 1. Write the task prompt to a file

```bash
cat > /tmp/task-prompt.md << 'EOF'
Your task description here.
EOF
```

### 2. Identify a free tmux pane

```bash
bash {SKILLS_DIR}/tmux-remote-control/scripts/tmux-list.sh
```

### 3. Launch agy + monitor in the pane

```bash
TARGET="{session}:{window}.{pane}"

tmux send-keys -t "$TARGET" \
  'cd /path/to/repo && agy -p="$(cat /tmp/task-prompt.md)" --output-format stream-json --dangerously-skip-permissions > /tmp/agy-output.jsonl 2>&1 &' Enter
sleep 3
tmux send-keys -t "$TARGET" \
  "python3 {SKILLS_DIR}/agy-sub-agent/scripts/monitor.py /tmp/agy-output.jsonl" Enter
```

### 4. Poll for completion

```bash
python3 {SKILLS_DIR}/agy-sub-agent/scripts/poll.py "$TARGET" --interval 30
```

`poll.py` exits `0` on success, `2` if the agent finished with an error,
`1` on poll timeout.

### 5. Check the result and verify

```bash
tmux send-keys -t "$TARGET" C-c   # stop the monitor if still running
jq -c 'select(.event=="result") | .result | {status, error, num_turns, usage}' /tmp/agy-output.jsonl
git log --oneline -5
```

## Full copy-paste pattern

```bash
cat > /tmp/task-prompt.md << 'EOF'
Your task here.
EOF

TARGET="{session}:{window}.{pane}"

tmux send-keys -t "$TARGET" \
  'cd /path/to/repo && agy -p="$(cat /tmp/task-prompt.md)" --output-format stream-json --dangerously-skip-permissions --model gemini-4-carbon-medium > /tmp/agy-output.jsonl 2>&1 &' Enter
sleep 3
tmux send-keys -t "$TARGET" \
  "python3 {SKILLS_DIR}/agy-sub-agent/scripts/monitor.py /tmp/agy-output.jsonl" Enter

python3 {SKILLS_DIR}/agy-sub-agent/scripts/poll.py "$TARGET" --interval 30

tmux send-keys -t "$TARGET" C-c
git log --oneline -5
```

## Agent / persona injection

`agy` has no `--system-prompt` flag. It loads **`AGENTS.md` and `GEMINI.md`
from the working directory** as instructions (both verified). Prefer
`GEMINI.md` so you don't overwrite a repo's own `AGENTS.md`, and only create it
if it doesn't already exist:

```bash
cd /path/to/repo
[ -e GEMINI.md ] && { echo "GEMINI.md exists; not overwriting"; exit 1; }
cp {SKILLS_DIR}/bart-adversarial-reviewer/references/bart.md GEMINI.md
agy -p="$(cat /tmp/task.md)" --output-format stream-json --dangerously-skip-permissions > /tmp/agy-output.jsonl 2>&1
rm GEMINI.md
```

Named agents: `agy agents` lists them; select with `--agent <name>`.

## Model selection

```bash
agy models                                    # what your account offers
agy -p="task" --model gemini-4-carbon-low     # fast, cheap
agy -p="task" --model gemini-4-carbon-medium  # balanced
agy -p="task" --model gemini-4-neon-high      # most capable
```

Model ids change with plan and release; always confirm with `agy models` and
test with `agy -p="say hello" --model <id>` before wiring into scripts.

## Script integration

```bash
agy -p="$(cat /tmp/task-prompt.md)" --output-format stream-json \
  --dangerously-skip-permissions > /tmp/out.jsonl 2>&1
rc=$?
status=$(jq -r 'select(.event=="result") | .result.status' /tmp/out.jsonl 2>/dev/null)
if [ "$rc" -ne 0 ] || [ "$status" != "SUCCESS" ]; then
  jq -r 'select(.event=="result") | .result.error' /tmp/out.jsonl 2>/dev/null || tail -5 /tmp/out.jsonl
  exit 1
fi
```

## Troubleshooting

**`Attach the prompt to the flag (-p='your prompt')`**: you piped the prompt on
stdin or left a bare `-p`. Use `-p="$(cat file)"`.

**Stuck with no `result` line**: missing `--dangerously-skip-permissions`, so it
waits on a permission prompt. Add `--print-timeout` to bound runs.

**`invalid model selection`**: the id isn't on your plan; run `agy models`.

**Leftover background runs**: kill finished or abandoned `agy` processes
(`pgrep -af agy`). Stray clients keep talking to the backend.

## Tests

```bash
uv run --with pytest pytest -q skills/agy-sub-agent/tests
```

Fixtures in `tests/fixtures/` are real `agy` 1.5.18 captures.
