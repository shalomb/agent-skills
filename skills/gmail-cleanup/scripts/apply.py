#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# ///
"""Apply tiered cleanup (WRITES to Gmail). Default is DRY RUN; pass --apply to execute.

  apply.py --sample 50            # dry-run a stratified random sample
  apply.py --sample 50 --apply    # apply it
  apply.py --tier high --apply    # apply a whole tier (after sample review)
Every run appends to $BASE/actions.jsonl so undo.py can reverse it.
"""
import argparse, json, os, random, subprocess, time, collections as Co
from pathlib import Path

BASE = Path(os.environ.get("BASE", Path.home() / ".local/share/gmail-cleanup"))
CLI = os.path.expanduser("~/.composio/composio")


def run(slug, data):
    for a in range(5):
        p = subprocess.run([CLI, "execute", slug, "-d", json.dumps(data)], capture_output=True, text=True)
        try:
            r = json.loads(p.stdout)
            if r.get("successful"): return r["data"]
            err = r.get("error")
        except Exception as e: err = f"{e} {p.stdout[:200]}"
        time.sleep(2 ** a * 2)
    raise RuntimeError(f"{slug} failed: {err}")


def label_ids():
    d = run("GMAIL_LIST_LABELS", {})
    return {l["name"]: l["id"] for l in d["labels"]}


def ensure_labels(names, apply):
    ids = label_ids()
    for n in names:
        if n not in ids:
            if apply: ids[n] = run("GMAIL_CREATE_LABEL", {"label_name": n})["id"]
            else: ids[n] = f"<would-create:{n}>"
    return ids


def plan(m):
    t, k = m["tier"], m.get("kind")
    if t == "high":    return ([f"cleanup/{k}"], ["INBOX", "UNREAD"])
    if t == "reading": return (["Reading"], ["INBOX"])
    if t == "medium":  return ([f"cleanup/review-{k}"], [])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int); ap.add_argument("--tier", action="append")
    ap.add_argument("--apply", action="store_true"); ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(BASE / "classified.jsonl")]
    done = set()
    if (BASE / "actions.jsonl").exists():
        done = {json.loads(l)["id"] for l in open(BASE / "actions.jsonl")}
    rows = [m for m in rows if m["tier"] in ("high", "reading", "medium") and m["id"] not in done]
    if a.tier: rows = [m for m in rows if m["tier"] in a.tier]
    if a.sample:
        rng = random.Random(a.seed); pick = []
        want = {"high": int(a.sample * .8), "reading": int(a.sample * .1)}
        want["medium"] = a.sample - sum(want.values())
        for t, n in want.items():
            pool = [m for m in rows if m["tier"] == t and "INBOX" in m["labels"]]
            pick += rng.sample(pool, min(n, len(pool)))
        rows = pick
    groups = Co.defaultdict(list)
    for m in rows:
        p = plan(m)
        if p: groups[(tuple(p[0]), tuple(p[1]))].append(m)
    need = {n for (add, _) in groups for n in add}
    ids = ensure_labels(need, a.apply)
    print(("APPLYING" if a.apply else "DRY RUN"), len(rows), "messages")
    for (add, rem), ms in groups.items():
        print(f"  add={list(add)} remove={list(rem)}  x{len(ms)}")
        if not a.apply: continue
        for i in range(0, len(ms), 1000):
            chunk = ms[i:i + 1000]
            run("GMAIL_BATCH_MODIFY_MESSAGES", {"userId": "me", "messageIds": [m["id"] for m in chunk],
                "addLabelIds": [ids[n] for n in add], "removeLabelIds": list(rem)})
            with open(BASE / "actions.jsonl", "a") as fh:
                for m in chunk:
                    removed = [r for r in rem if r in m["labels"]]
                    fh.write(json.dumps({"id": m["id"], "ts": int(time.time()), "add": [ids[n] for n in add], "removed": removed,
                                         "tier": m["tier"], "from": m["from"], "subject": m.get("subject")}) + "\n")
    if not a.apply: print("(nothing changed; add --apply)")


main()
