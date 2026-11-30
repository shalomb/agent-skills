#!/usr/bin/env python3
"""Build, preview and post a structured Jira comment (ADF) from a slot file.

A slot file (JSON) holds only content. This script turns it into Atlassian
Document Format: a short visible top (headline, intro, summary table, must-do
list, decisions) and folded `expand` sections with the detail.

Usage:
  adf_comment.py SPEC.json [--out DIR] [--mention-id ID] [--post]

Default is a dry run: it writes DIR/comment.json and DIR/preview.md and posts
nothing. With --post it posts once, retries once without `expand` if Jira
rejects it, then reads the comment back and compares node counts.
Auth: ~/.netrc entry for the Jira host (login = email, password = API token).
Inline markup in any text slot: **bold**, `code`, [text](url).
"""
import argparse, base64, json, netrc, os, re, sys, urllib.error, urllib.parse, urllib.request
from collections import Counter

REQUIRED = ("issue", "headline", "intro", "summary_table", "decisions")
BLOCKS = ("para", "list", "table", "code")
INLINE = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)\s]+)\)")


class SpecError(ValueError):
    pass


# ---- inline markup -------------------------------------------------------------
def text(s, *marks, href=None):
    m = [{"type": k} for k in marks]
    if href:
        m.append({"type": "link", "attrs": {"href": href}})
    node = {"type": "text", "text": s}
    if m:
        node["marks"] = m
    return node


def inline(s):
    """Text with **bold**, `code` and [text](url) as ADF text nodes."""
    out, pos = [], 0
    for m in INLINE.finditer(s):
        if m.start() > pos:
            out.append(text(s[pos:m.start()]))
        code, bold, label, href = m.groups()
        if code is not None:
            out.append(text(code, "code"))
        elif bold is not None:
            out.append(text(bold, "strong"))
        else:
            out.append(text(label, href=href))
        pos = m.end()
    if pos < len(s):
        out.append(text(s[pos:]))
    return out


# ---- blocks --------------------------------------------------------------------
def para(s, lead=None):
    return {"type": "paragraph", "content": (lead or []) + inline(s)}


def bullets(items):
    return {"type": "bulletList",
            "content": [{"type": "listItem", "content": [para(i)]} for i in items]}


def table(spec, where):
    head, rows = spec.get("head"), spec.get("rows")
    if not head or rows is None:
        raise SpecError(f"{where}: a table needs 'head' and 'rows'")
    for n, row in enumerate(rows):
        if len(row) != len(head):
            raise SpecError(f"{where}: row {n + 1} has {len(row)} cells, head has {len(head)}")

    def cell(kind, value):
        return {"type": kind, "attrs": {}, "content": [para(str(value))]}

    header = {"type": "tableRow",
              "content": [{"type": "tableHeader", "attrs": {}, "content": [
                  {"type": "paragraph", "content": [text(h, "strong")]}]} for h in head]}
    body = [{"type": "tableRow", "content": [cell("tableCell", v) for v in row]} for row in rows]
    return {"type": "table", "attrs": {"isNumberColumnEnabled": False, "layout": "default"},
            "content": [header] + body}


def block(b, where):
    kind = b.get("kind")
    if kind not in BLOCKS:
        raise SpecError(f"{where}: unknown block kind '{kind}' (use one of {', '.join(BLOCKS)})")
    value = b.get("value")
    if kind == "para":
        return para(value)
    if kind == "list":
        return bullets(value)
    if kind == "table":
        return table(value, where)
    return {"type": "codeBlock", "attrs": {"language": b.get("lang", "text")}, "content": [text(value)]}


# ---- document ------------------------------------------------------------------
def build(spec, mention_id=None):
    missing = [k for k in REQUIRED if not spec.get(k)]
    if missing:
        raise SpecError("missing required slots: " + ", ".join(missing))
    lead = []
    if spec.get("mention") and mention_id:
        lead = [{"type": "mention", "attrs": {"id": mention_id, "text": "@" + spec["mention"]}}, text(" ")]
    elif spec.get("mention"):
        lead = [text(spec["mention"], "strong"), text(" ")]
    content = [{"type": "paragraph", "content": [text(spec["headline"], "strong")]},
               para(spec["intro"], lead),
               table(spec["summary_table"], "summary_table")]
    if spec.get("must_do"):
        content += [para(spec.get("must_do_title", "**Must do:**")), bullets(spec["must_do"])]
    content.append(para(spec["decisions"], [text("Decisions for you:", "strong"), text(" ")]))
    sections = spec.get("sections", [])
    if sections:
        content.append({"type": "rule"})
    for n, sec in enumerate(sections):
        where = f"sections[{n}] '{sec.get('title', '')}'"
        if not sec.get("title"):
            raise SpecError(f"sections[{n}]: missing 'title'")
        content.append({"type": "expand", "attrs": {"title": sec["title"]},
                        "content": [block(b, where) for b in sec.get("blocks", [])]})
    return {"type": "doc", "version": 1, "content": content}


def without_expand(doc):
    """Same document with each fold turned into a level-3 heading and its content."""
    flat = []
    for node in doc["content"]:
        if node["type"] == "expand":
            flat.append({"type": "heading", "attrs": {"level": 3}, "content": [text(node["attrs"]["title"])]})
            flat += node["content"]
        else:
            flat.append(node)
    return {**doc, "content": flat}


def count(node):
    c = Counter([node.get("type")])
    for child in node.get("content", []):
        c += count(child)
    return c


def compare(sent, got):
    """Structural node types that Jira dropped or changed in number.

    Text nodes are not compared: Jira merges adjacent text nodes with the same marks.
    """
    a, b = count(sent), count(got)
    keys = (set(a) | set(b)) - {"text"}
    return [f"{k}: sent {a[k]}, got {b[k]}" for k in sorted(keys) if a[k] != b[k]]


# ---- markdown preview ----------------------------------------------------------
def preview(node):
    k = node.get("type")
    if k == "text":
        s = node["text"]
        marks = {m["type"]: m for m in node.get("marks", [])}
        if "code" in marks:
            s = f"`{s}`"
        if "strong" in marks:
            s = f"**{s}**"
        if "link" in marks:
            s = f"[{s}]({marks['link']['attrs']['href']})"
        return s
    if k == "mention":
        return node["attrs"]["text"]
    inner = "".join(preview(c) for c in node.get("content", []))
    if k == "paragraph":
        return inner + "\n\n"
    if k == "heading":
        return "#" * node["attrs"]["level"] + " " + inner + "\n\n"
    if k == "rule":
        return "---\n\n"
    if k == "codeBlock":
        return "```" + node["attrs"].get("language", "") + "\n" + inner + "\n```\n\n"
    if k == "bulletList":
        return "".join("- " + preview(i).strip() + "\n" for i in node["content"]) + "\n"
    if k == "expand":
        return f"<details><summary>{node['attrs']['title']}</summary>\n\n{inner}</details>\n\n"
    if k == "table":
        rows = [[preview(c).strip().replace("\n", " ").replace("|", "\\|") for c in r["content"]]
                for r in node["content"]]
        lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
        return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows[1:]]) + "\n\n"
    return inner


# ---- Jira API ------------------------------------------------------------------
def jira_api(base):
    host = urllib.parse.urlparse(base).hostname
    auth = netrc.netrc().authenticators(host)
    if not auth:
        raise SystemExit(f"no ~/.netrc entry for {host}")
    token = base64.b64encode(f"{auth[0]}:{auth[2]}".encode()).decode()

    def call(method, path, body=None):
        req = urllib.request.Request(base.rstrip("/") + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": "Basic " + token, "Accept": "application/json",
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    return call


def find_account(api, name):
    users = api("GET", "/rest/api/3/user/search?query=" + urllib.parse.quote(name))
    exact = [u for u in users if u.get("displayName", "").lower() == name.lower()]
    pick = exact or users
    if len(pick) != 1:
        raise SystemExit(f"mention '{name}': {len(pick)} matches; pass --mention-id")
    return pick[0]["accountId"]


def post(api, issue, doc, log=print):
    path = f"/rest/api/3/issue/{issue}/comment"
    try:
        created = api("POST", path, {"body": doc})
    except urllib.error.HTTPError as err:
        if err.code != 400:
            raise
        log("Jira refused the document (400); retrying once without expand")
        doc = without_expand(doc)
        created = api("POST", path, {"body": doc})
    got = api("GET", f"{path}/{created['id']}")
    return created["id"], compare(doc, got["body"])


def main(argv=None, api=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("spec")
    ap.add_argument("--out", default=None, help="folder for comment.json and preview.md")
    ap.add_argument("--mention-id", default=None)
    ap.add_argument("--post", action="store_true", help="post the comment (default: dry run)")
    ap.add_argument("--base", default=os.environ.get("JIRA_BASE_URL"),
                    help="Jira site, e.g. https://example.atlassian.net (default: $JIRA_BASE_URL)")
    a = ap.parse_args(argv)
    if a.post and not a.base:
        print("--post needs --base or JIRA_BASE_URL", file=sys.stderr)
        return 2
    with open(a.spec) as f:
        spec = json.load(f)
    out = a.out or os.path.join("/tmp", "adf-comment-" + spec.get("issue", "draft"))
    os.makedirs(out, mode=0o700, exist_ok=True)

    mention_id = a.mention_id
    if spec.get("mention") and not mention_id and a.post:
        api = api or jira_api(a.base)
        mention_id = find_account(api, spec["mention"])
    try:
        doc = build(spec, mention_id)
    except SpecError as err:
        print(f"spec error: {err}", file=sys.stderr)
        return 2
    with open(os.path.join(out, "comment.json"), "w") as f:
        json.dump({"body": doc}, f, indent=1)
    with open(os.path.join(out, "preview.md"), "w") as f:
        f.write(preview(doc))
    print(f"wrote {out}/comment.json and {out}/preview.md")
    if not a.post:
        print("dry run: nothing posted (use --post)")
        return 0
    api = api or jira_api(a.base)
    cid, diff = post(api, spec["issue"], doc)
    print(f"posted comment {cid}: {a.base}/browse/{spec['issue']}?focusedCommentId={cid}")
    if diff:
        print("read-back differs: " + "; ".join(diff), file=sys.stderr)
        return 1
    print("read-back: all node types kept")
    return 0


if __name__ == "__main__":
    sys.exit(main())
