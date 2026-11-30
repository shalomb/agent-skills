#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# ///
"""Reverse logged actions: remove added labels, restore removed ones (INBOX/UNREAD).
  undo.py [--since EPOCH] [--apply]   (dry-run unless --apply)"""
import argparse, json, os, subprocess, collections as Co
from pathlib import Path
BASE = Path(os.environ.get("BASE", Path.home() / ".local/share/gmail-cleanup")); CLI = os.path.expanduser("~/.composio/composio")
ap = argparse.ArgumentParser(); ap.add_argument("--since", type=int, default=0); ap.add_argument("--apply", action="store_true"); a = ap.parse_args()
G = Co.defaultdict(list)
for l in open(BASE / "actions.jsonl"):
    r = json.loads(l)
    if r["ts"] >= a.since: G[(tuple(r["add"]), tuple(r["removed"]))].append(r["id"])
for (add, rem), ids in G.items():
    print(f"restore x{len(ids)}: remove {list(add)} add back {list(rem)}")
    if a.apply:
        for i in range(0, len(ids), 1000):
            p = subprocess.run([CLI, "execute", "GMAIL_BATCH_MODIFY_MESSAGES", "-d", json.dumps({"userId": "me", "messageIds": ids[i:i+1000], "addLabelIds": list(rem), "removeLabelIds": list(add)})], capture_output=True, text=True)
            assert json.loads(p.stdout).get("successful"), p.stdout[:300]
if a.apply: (BASE / "actions.jsonl").rename(BASE / f"actions.undone.{os.getpid()}.jsonl")
else: print("(dry run; add --apply)")
