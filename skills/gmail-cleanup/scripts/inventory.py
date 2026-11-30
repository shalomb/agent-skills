#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# ///
"""Read-only Gmail inventory via the Composio CLI.

Shards the mailbox by year, fetches metadata in parallel, writes one JSONL per
year to $OUT (default ~/.local/share/gmail-cleanup/inventory). Resumable: a
<year>.token file stores the next page token; a <year>.done file marks completion.
Never modifies mail.
"""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(os.environ.get("OUT", Path.home() / ".local/share/gmail-cleanup/inventory"))
WORKERS = int(os.environ.get("WORKERS", "6"))
PAGE = int(os.environ.get("PAGE", "100"))
FIRST, LAST = int(os.environ.get("FIRST", "2004")), int(os.environ.get("LAST", time.gmtime().tm_year))
COMPOSIO = os.path.expanduser("~/.composio/composio")


def call(args: dict, retries: int = 6) -> dict:
    for attempt in range(retries):
        p = subprocess.run([COMPOSIO, "execute", "GMAIL_FETCH_EMAILS", "-d", json.dumps(args)],
                           capture_output=True, text=True)
        try:
            r = json.loads(p.stdout)
            if r.get("storedInFile"):
                r = json.loads(Path(r["outputFilePath"]).read_text())
            if r.get("successful"):
                return r["data"]
            err = str(r.get("error"))
        except Exception as e:  # noqa: BLE001
            err = f"{e}: {p.stdout[:200]} {p.stderr[:200]}"
        time.sleep(min(60, 2 ** attempt * 2))
    raise RuntimeError(f"fetch failed after {retries} tries: {err}")


def slim(m: dict) -> dict:
    hdr = {h["name"].lower(): h["value"] for h in (m.get("payload") or {}).get("headers", [])}
    return {
        "id": m["messageId"], "thread": m.get("threadId"), "ts": m.get("messageTimestamp"),
        "from": m.get("sender") or hdr.get("from"), "subject": m.get("subject"),
        "labels": m.get("labelIds", []), "att": len(m.get("attachmentList") or []),
        "unsub": hdr.get("list-unsubscribe"), "list_id": hdr.get("list-id"),
    }


def shard(year: int) -> tuple[int, int]:
    tok_f, done_f, out_f = OUT / f"{year}.token", OUT / f"{year}.done", OUT / f"{year}.jsonl"
    if done_f.exists():
        return year, -1
    token = tok_f.read_text().strip() if tok_f.exists() else None
    n = 0
    with out_f.open("a") as fh:
        while True:
            args = {"query": f"after:{year}/01/01 before:{year + 1}/01/01", "verbose": False,
                    "max_results": PAGE, "include_payload": True}
            if token:
                args["page_token"] = token
            d = call(args)
            for m in d.get("messages") or []:
                fh.write(json.dumps(slim(m)) + "\n")
                n += 1
            fh.flush()
            token = d.get("nextPageToken")
            if not token:
                done_f.touch(); tok_f.unlink(missing_ok=True)
                break
            tok_f.write_text(token)
            print(f"[{year}] {n}", flush=True)
    return year, n


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(WORKERS) as ex:
        for y, n in ex.map(shard, range(LAST, FIRST - 1, -1)):
            print(f"== {y}: {'already done' if n < 0 else n}", flush=True)
    print("inventory complete", OUT)
