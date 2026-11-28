---
name: codemode-patterns
description: "Use the `codemode` tool as code-as-a-plan: one JavaScript script that composes tool calls, filters output in the sandbox and returns only the shaped result. Triggers on: codemode, batch tool calls, parallel tool calls, filter large output, tool output too big, searchTools, classify, decision model, store()/load()."
---

# Codemode patterns

`codemode` input is raw JS (no JSON, no fence), run as an async function body in QuickJS: top-level `await`/`return` work; no Node, fs, network or timers. Only the script's output reaches you. Write one script that does the whole job instead of one tool call per step.

## When to use

| Situation | Choice |
|---|---|
| One simple call whose result needs your judgement | direct tool call |
| >=2 independent calls | script (fan-out) |
| Output you will scan or filter (tests, logs, grep) | script |
| Mechanical dependent chain (list -> read -> extract) | script |
| Finding an unknown tool | script (`searchTools`) |
| Loop over many items | script |
| Multi-turn cursor or pagination | script + `store`/`load` |
| Long-running work | `bg_run`, never codemode |

## a. Fan-out, errors kept

```js
const calls = { a: () => tools.read({ path: "a.txt" }), b: () => tools.bash({ command: "git status -s" }) };
const names = Object.keys(calls);
const res = await Promise.allSettled(names.map((n) => calls[n]()));
return Object.fromEntries(names.map((n, i) => [n, res[i].status === "fulfilled" ? res[i].value : { error: String(res[i].reason) }]));
```
Run independent calls concurrently; label each result and keep failures instead of aborting.

## b. Big command output

```js
// @options: {"timeout_ms": 300000}
const r = await tools.bash({ command: "npm test 2>&1" });
const lines = r.output.split("\n");
const failing = lines.filter((l) => /^\s*(FAIL|✗|×|not ok)/.test(l));
return { exit: r.exit_code, secs: r.wall_time_seconds, truncated: r.truncated, full: r.full_output_path, failing, tail: lines.slice(-30) };
```
`bash` resolves to `{ output, truncated, full_output_path, exit_code, wall_time_seconds }` (also on non-zero exit); `output` holds up to 1 MiB, so filter with regex or `JSON.parse` and return only the slice. The `// @options:` line must be the FIRST line or the call fails.

## c. Grep-in-JS

```js
const files = (await tools.bash({ command: "fd -t f -e ts src" })).output.split("\n").filter(Boolean);
const texts = await Promise.all(files.map((path) => tools.read({ path })));
const hits = [];
files.forEach((file, i) => {
  if (typeof texts[i] !== "string") return; // images resolve to an image block
  texts[i].split("\n").forEach((text, n) => { if (/TODO|FIXME/.test(text)) hits.push({ file, line: n + 1, text: text.trim() }); });
});
return hits;
```
List, read all in parallel, scan in JS and return only `{file, line, text}`; `read` resolves to plain text (image files give an image block).

## d. Discovery in one script

```js
const found = await searchTools("read file", { limit: 5 });
const info = await describeTool(found[0].name);
text(info);                                  // description + TS declaration
return await tools[found[0].name]({ path: "README.md" });
```
Search, inspect the declaration, then call, all in one turn. Names are mangled to identifiers: `mcp__dev-radius__search` is `tools.mcp__dev_radius__search`. Also `describeNamespace(name)` and `ALL_TOOLS`. Use `tool_search` only when a tool must stay declared across turns.

## e. store()/load() cursor

```js
const state = load("scan") ?? { cursor: null, ids: [] };
const page = await tools.bash({ command: `my-list --after ${state.cursor ?? ""} --limit 50` });
const items = JSON.parse(page.output);
state.ids.push(...items.map((x) => x.id));
state.cursor = items.at(-1)?.id ?? null;
store("scan", state);                        // kept only if the script succeeds
return { got: items.length, total: state.ids.length, cursor: state.cursor };
```
Keep ids, cursors and summaries between calls (<=256K chars per value, 1 MiB total, no images); `store(k, undefined)` deletes; writes persist only on success.

## f. Decision models

**PROFILE POLICY: only in profiles whose AGENTS.md allows decision models; the work profile forbids them.**

```js
// Triage: classify failing tests (4 concurrent slots; extra calls queue)
const [m] = await models.getAvailableOfType("classifier");
if (!m) return "no classifier available";
const rs = await Promise.all(failures.map((f) => models.classify(m, {
  state: { name: f.name, error: f.error },
  questions: { kind: { type: "choice", instructions: "Why did this test fail?",
    criteria: { flaky: "Passes on retry, timing/order", env: "Missing tool, path, credential", regression: "Real code defect" } } },
})));
return rs.map((r, i) => r.stopReason !== "stop"
  ? { test: failures[i].name, error: r.errorMessage }
  : { test: failures[i].name, kind: r.answers.kind.choice, conf: r.answers.kind.confidence });
```
```js
// Gating: score diff hunks 0-3 risk
const rs = await Promise.all(hunks.map((h) => models.classify(m, {
  state: { hunk: h },
  questions: { risk: { type: "score", instructions: "Risk of this change?", criteria: ["cosmetic", "low", "medium", "high"] } },
})));
return rs.map((r, i) => (r.stopReason === "stop" ? { i, risk: r.answers.risk.score } : { i, error: r.errorMessage }));
```
`classify` never throws on provider errors: check `stopReason !== "stop"`. Question types: `choice` (criteria map), `score` (criteria array, lowest first), `bool` (`{true,false}`). For images pass `images: [await tools.read({ path })]` to a model whose `input` includes `"image"`.

## Rules

- Never use codemode for long-running work; use `bg_run`.
- Scripts cannot nest `codemode`.
- Tool calls are real and not rolled back on failure: put reads before writes.
- No timers; never await a promise that cannot settle (fails immediately).
- Max 2 codemode workers per process; parallel sub-agents contend for them.
- Cap returned text with `// @options: {"max_output_tokens": N}` (first line).
- Write large data with `tools.write` instead of returning it.
- The shell guards (modern-cli-overrides, uv) apply to `tools.bash` inside scripts too: `grep`/`find`/`sed`/`pip` are rejected there as well.
- More limits: `references/gotchas.md`.

## Verification

Run this harmless script through `codemode`; expect five PASS lines.

```js
const out = [];
const check = (n, ok) => out.push(`${ok ? "PASS" : "FAIL"} ${n}`);
try { // a
  const r = await Promise.allSettled([tools.bash({ command: "printf ok" }), tools.read({ path: "/nonexistent/x" })]);
  check("a fan-out", r[0].status === "fulfilled" && r[0].value.output === "ok" && r[1].status === "rejected");
} catch (e) { check("a fan-out", false); }
try { // b
  const r = await tools.bash({ command: "printf 'x\\nFAIL t1\\ny\\n'" });
  const f = r.output.split("\n").filter((l) => /^FAIL/.test(l));
  check("b bash filter", f.length === 1 && r.exit_code === 0 && r.truncated === false);
} catch (e) { check("b bash filter", false); }
try { // c
  const p = "/home/unop/.pi/agent/skills/codemode-patterns/SKILL.md";
  const t = await tools.read({ path: p });
  check("c read+scan", typeof t === "string" && t.split("\n").some((l) => /^# Codemode patterns/.test(l)));
} catch (e) { check("c read+scan", false); }
try { // d
  const found = await searchTools("read");
  check("d searchTools", Array.isArray(found) && found.length > 0 && !!(await describeTool(found[0].name)));
} catch (e) { check("d searchTools", false); }
try { // e
  store("cm_verify", { n: 1 });
  check("e store/load", true); // value is visible to load() only in the next call
} catch (e) { check("e store/load", false); }
return out.join("\n");
```
Because stores commit only on success, confirm (e) with a second script: `return load("cm_verify")?.n === 1 ? "PASS e load" : "FAIL e load"`, then `store("cm_verify", undefined)`.
