#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# ///
"""Tiered Gmail classifier (read-only). Tiers: keep | reading | high | medium | low.

high    -> label cleanup/<kind>, archive, mark read   (only sure junk)
medium  -> label only, stays in INBOX                 (mixed/borderline)
reading -> label Reading, skip inbox                  (newsletters you do read)
keep/low-> untouched
"""
import json, glob, re, os, collections as Co
from pathlib import Path

BASE = Path(os.environ.get("BASE", Path.home() / ".local/share/gmail-cleanup"))
READING_DOMAINS = {"jhall.io", "eff.org", "stackoverflow.email", "hello.stackoverflow.email"}  # user-approved
READING_NAMES = re.compile(r"(Pragmatic Engineer|Kent Beck|John Cutler|Big Technology)", re.I)  # substack publications
IMPORTANT_LABEL_PREFIXES = ("Family_and_Friends", "Receipts", "expenses", "Projects")
PERSONAL_DOM = {"gmail.com", "googlemail.com", "yahoo.co.uk", "yahoo.com", "hotmail.com", "hotmail.co.uk",
                "outlook.com", "icloud.com", "live.com", "protonmail.com", "me.com"}
TRANSACTIONAL = re.compile(
    r"(meeting|appointment|invitation|interview|expire|expired|expires|purchase|thank you for (your|ordering|registering|booking|signing)|registration|registered|enrol|certificate|exam\b|welcome to|subscription|receipt|invoice|\bbill\b|billing|statement|\border\b|shipped|shipment|delivery|delivered|dispatch|booking|"
    r"reservation|ticket|itinerary|confirm|payment|paid|refund|renewal|security alert|sign.?in|password|verification|"
    r"one.time|\bcode\b|faktúr|objednávk|platba|výpis|zásielk|poist|tax|warranty|your account)", re.I)
FINANCE_DOM = re.compile(r"(bank|paypal|revolut|wise\.com|halifax|tatrabanka|telekom|vodafone|utilitywarehouse|\.gov|hmrc|insurance|poist)", re.I)
BULK_DOM = re.compile(r"(substack|aliexpress|linkedin|strava|meetup|songkick|youtube|mailchimp|sendgrid|wordpress|itrevolution|"
                      r"beatobook|zwift|gartner|hashicorp|grafana|nagios|fundplaza|harvardonline|medium\.com|quora|"
                      r"facebookmail|twitter|pinterest)", re.I)
MIXED_DOM = re.compile(r"(^|\.)(google|googlemail|amazon\.[a-z.]+|apple|microsoft|paypal|github)(\.com)?$|^amazon\.|\.ac\.uk$|\.edu$", re.I)  # mixed transactional+marketing: never HIGH
NOTIFY_DOM = re.compile(r"(github\.com|notify\.cloudflare|accounts\.google\.com)", re.I)


def _dom(s):
    m = re.search(r"<([^>]+)>", s or "")
    a = (m.group(1) if m else (s or "")).lower()
    return a.split("@")[-1], a


def load():
    names = json.load(open(BASE / "labels.json"))
    M = {}
    for f in glob.glob(str(BASE / "inventory/*.jsonl")):
        for l in open(f):
            m = json.loads(l); M[m["id"]] = m
    for m in M.values():
        m["dom"], m["addr"] = _dom(m["from"])
        m["label_names"] = [names.get(l, l) for l in m["labels"]]
    return list(M.values())


def important_reason(m):
    if "STARRED" in m["labels"]: return "starred"
    for n in m.get("label_names", []):
        if n.startswith(IMPORTANT_LABEL_PREFIXES): return "label:" + n.split("/")[0]
    return None


def build_context(data, learn_from=None):
    """Learn protected domains (from important mail) and per-domain read rates."""
    protected = set()
    stats = Co.defaultdict(lambda: [0, 0])
    for m in data:
        if important_reason(m) and (learn_from is None or m["id"] in learn_from):
            protected.add(m["dom"])
        s = stats[m["dom"]]; s[0] += 1; s[1] += "UNREAD" not in m["labels"]
    protected -= PERSONAL_DOM | READING_DOMAINS  # personal domains handled separately
    return {"protected": protected, "stats": stats}


def tier(m, ctx, blind=False):
    """blind=True ignores your labels/stars on THIS message (simulates new, unlabelled mail)."""
    L, d = set(m["labels"]), m["dom"]
    if L & {"SENT", "DRAFT", "CHAT"}: return "keep"
    if not blind and ("STARRED" in L or important_reason(m)): return "keep"
    if d in READING_DOMAINS or (d == "substack.com" and READING_NAMES.search(m["from"] or "")): return "reading"
    if d in PERSONAL_DOM and not m["unsub"]: return "keep"
    subj = m.get("subject") or ""
    transactional = bool(TRANSACTIONAL.search(subj)) or bool(FINANCE_DOM.search(d))
    bulkish = bool(L & {"CATEGORY_PROMOTIONS", "CATEGORY_SOCIAL"}) or bool(m["unsub"] or m.get("list_id")) or bool(BULK_DOM.search(d))
    if transactional: return "keep" if not bulkish else "medium"
    if d in ctx["protected"]: return "medium" if bulkish else "low"
    if NOTIFY_DOM.search(d) or MIXED_DOM.search(d): return "medium"
    n, read = ctx["stats"][d]
    read_rate = read / n if n else 0
    if bulkish:
        return "high" if read_rate < 0.5 or "CATEGORY_PROMOTIONS" in L else "medium"
    return "low"


def kind(m):
    L = set(m["labels"])
    if "CATEGORY_SOCIAL" in L: return "social"
    if "CATEGORY_PROMOTIONS" in L: return "promotions"
    return "newsletters"


if __name__ == "__main__":
    data = load(); ctx = build_context(data)
    out = Co.Counter(); rows = []
    for m in data:
        m["tier"] = tier(m, ctx); m["kind"] = kind(m) if m["tier"] in ("high", "medium") else None
        out[m["tier"]] += 1; rows.append(m)
    with open(BASE / "classified.jsonl", "w") as fh:
        for m in rows: fh.write(json.dumps({k: v for k, v in m.items() if k != "label_names"}) + "\n")
    print(dict(out), "protected domains:", len(ctx["protected"]))
    hi = Co.Counter((m["kind"], m["dom"]) for m in rows if m["tier"] == "high")
    print("HIGH by kind:", dict(Co.Counter(m["kind"] for m in rows if m["tier"] == "high")))
    print("top HIGH senders:", hi.most_common(12))
