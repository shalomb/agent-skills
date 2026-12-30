#!/usr/bin/env python3
"""
monitor.py — Live dashboard for agy stream-json JSONL output.

Watches a JSONL stream from `agy -p=... --output-format stream-json` and
displays a live dashboard.

agy JSONL schema (agy 1.5.x):
  {"event":"init","conversation_id":"...","init":{"model":"...","cwd":"...","tools":[...]}}
  {"event":"step_update","step_update":{"step_index":N,"state":"ACTIVE|DONE",
      "step_type":"user_input|agent_response|tool|system_message",
      "text_delta":"...",                                   <- agent_response chunks
      "tool_name":"run_command","tool_info":{"parameters":{...}},   <- tool steps
      "usage":{...}}}
  {"event":"result","result":{"status":"SUCCESS|ERROR","response":"...",
      "error":"...","usage":{...},"duration_seconds":N}}    <- completion signal

Lines that are not JSON (stderr merged with 2>&1) are kept as errors when
they look like one.

Usage:
    python3 monitor.py /tmp/agy-output.jsonl
    python3 monitor.py /tmp/agy-output.jsonl --interval 5 --no-clear
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

SHELL_TOOLS = {"run_command", "send_command_input"}
WRITE_TOOLS = {"write_file", "write_to_file", "replace_file_content",
               "multi_replace_file_content", "sed_file", "notebook_edit"}
READ_TOOLS = {"view_file", "read_file", "list_dir", "find_by_name", "grep_search"}
TEST_WORDS = ("pytest", "just test", "make test", "npm test", "cargo test", "bun test", "go test")


def _param(params: dict, *names: str) -> str:
    for n in names:
        if params.get(n):
            return str(params[n])
    return str(params)


def _describe_tool(name: str, params: dict) -> tuple:
    if name in SHELL_TOOLS:
        return ("shell", _param(params, "CommandLine", "command", "Input")[:100])
    if name in WRITE_TOOLS:
        path = _param(params, "Path", "TargetFile", "AbsolutePath", "path")
        return (name, path.split("/")[-1])
    if name in READ_TOOLS:
        path = _param(params, "Path", "AbsolutePath", "DirectoryPath", "SearchPath", "path")
        return ("read", path.split("/")[-1])
    return (name, str(params)[:60])


def parse_events(path: str) -> dict:
    tools = []
    edits = []
    commits = []
    test_results = []
    errors = []
    assistant_text = ""
    is_done = False
    status = ""
    total_lines = 0
    session_id = ""
    model = ""
    stats = {}
    seen_tool_steps = set()

    with open(path) as f:
        for line in f:
            total_lines += 1
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                if line.lower().startswith(("error", "fatal", "panic")):
                    errors.append(line[:80])
                continue
            if not isinstance(d, dict):
                continue

            ev = d.get("event", "")

            if ev == "init":
                session_id = (d.get("conversation_id") or "")[:8]
                model = (d.get("init") or {}).get("model", "")

            elif ev == "step_update":
                step = d.get("step_update") or {}
                kind = step.get("step_type", "")
                if kind == "agent_response":
                    assistant_text += step.get("text_delta", "")
                elif kind == "tool":
                    key = step.get("step_index")
                    if key in seen_tool_steps:
                        continue
                    seen_tool_steps.add(key)
                    name = step.get("tool_name", "?")
                    params = (step.get("tool_info") or {}).get("parameters") or {}
                    label, detail = _describe_tool(name, params)
                    tools.append((label, detail))
                    if label == "shell":
                        if any(w in detail for w in TEST_WORDS):
                            test_results.append(f"→ {detail[:70]}")
                        if "git commit" in detail:
                            commits.append(detail[:80])
                    elif name in WRITE_TOOLS:
                        edits.append(detail)

            elif ev == "result":
                res = d.get("result") or {}
                is_done = True
                status = res.get("status", "")
                stats = dict(res.get("usage") or {})
                if "duration_seconds" in res:
                    stats["duration_seconds"] = res["duration_seconds"]
                if res.get("response"):
                    assistant_text = res["response"]
                if res.get("error"):
                    errors.append(str(res["error"])[:80])

    return {
        "total_lines": total_lines,
        "tool_count": len(tools),
        "tools": tools,
        "edits": sorted(set(edits)),
        "commits": commits,
        "test_results": test_results[-5:],
        "errors": errors[-5:],
        "last_text": assistant_text[-200:],
        "is_done": is_done,
        "status": status,
        "file_size": os.path.getsize(path),
        "session_id": session_id,
        "model": model,
        "stats": stats,
    }


def render(data: dict, path: str, clear: bool = True):
    if clear:
        os.system("clear")

    if not data["is_done"]:
        done_icon = "⏳ RUNNING"
    elif data["status"] == "SUCCESS":
        done_icon = "✅ DONE"
    else:
        done_icon = f"❌ {data['status'] or 'FAILED'}"
    size_kb = data["file_size"] / 1024
    W = 62

    def row(text):
        text = str(text)[:W - 4]
        print(f"║  {text:<{W - 4}} ║")

    def sep():
        print(f"╠{'═' * W}╣")

    print(f"╔{'═' * W}╗")
    row(f"agy Sub-Agent Monitor                     {done_icon}")
    sep()
    row(f"File: {Path(path).name:<34} {size_kb:>7.0f} KB")
    row(f"Events: {data['total_lines']:<10}  Tool calls: {data['tool_count']}")
    if data["session_id"] or data["model"]:
        row(f"Session: {data['session_id']}  Model: {data['model'][:30]}")

    if data["stats"]:
        s = data["stats"]
        tok_in = s.get("input_tokens", s.get("total_tokens", "?"))
        tok_out = s.get("output_tokens", "?")
        dur = s.get("duration_seconds", "?")
        dur = f"{dur:.1f}s" if isinstance(dur, (int, float)) else dur
        row(f"Tokens in/out: {tok_in}/{tok_out}  Duration: {dur}")

    sep()

    tool_types = {}
    for name, _ in data["tools"]:
        tool_types[name] = tool_types.get(name, 0) + 1
    parts = [f"{k}={v}" for k, v in sorted(tool_types.items())]
    row(f"Tools: {', '.join(parts) or 'none yet'}")
    sep()

    files = ", ".join(data["edits"][:6]) or "none yet"
    row(f"Files edited: {files}")
    sep()

    if data["commits"]:
        for c in data["commits"][-3:]:
            row(f"📦 {c[:W - 7]}")
    else:
        row("📦 No commits yet")
    sep()

    if data["test_results"]:
        for t in data["test_results"][-3:]:
            row(f"🧪 {t[:W - 7]}")
    else:
        row("🧪 No test runs yet")

    if data["errors"]:
        sep()
        for e in data["errors"][-3:]:
            row(f"❌ {e[:W - 7]}")

    sep()
    row("Recent activity:")
    for name, detail in data["tools"][-5:]:
        icon = {"shell": "⚡", "read": "📖", "replace_file_content": "✏️ ",
                "multi_replace_file_content": "✏️ ", "write_file": "📝",
                "write_to_file": "📝"}.get(name, "🔧")
        row(f"  {icon}{name}: {detail[:W - 12]}")
    sep()

    text = data["last_text"].replace("\n", " ")[:W * 2]
    row(f"💬 {text[:W - 7]}")
    if len(text) > W - 7:
        row(f"   {text[W - 7:(W - 7) * 2]}")

    print(f"╚{'═' * W}╝")
    print(f"  Refreshing — Ctrl+C to exit")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("jsonl_file")
    parser.add_argument("--interval", type=int, default=2)
    parser.add_argument("--no-clear", action="store_true")
    args = parser.parse_args()

    path = args.jsonl_file
    if not os.path.exists(path):
        print(f"Waiting for {path}...")
        for _ in range(60):
            if os.path.exists(path):
                break
            time.sleep(1)
        else:
            print(f"Timed out waiting for {path}")
            sys.exit(1)

    try:
        while True:
            data = parse_events(path)
            render(data, path, clear=not args.no_clear)
            if data["is_done"]:
                print("\n  Agent finished.")
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n  Monitor stopped.")


if __name__ == "__main__":
    main()
