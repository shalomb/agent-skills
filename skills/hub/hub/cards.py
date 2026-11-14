"""Turn artefacts under the agent-skills shadow root into search cards.

A card: id, source, title, summary, url, date, repo, worktree, tags, kv.
Each source has one adapter. An adapter that fails is skipped with a warning,
so one broken source never hides the others.
"""
import hashlib
import html
import json
import pathlib
import re
import sys

FRONT = re.compile(r"^---\n(.*?)\n---\n", re.S)


def card(source, key, title, url, *, summary="", date="", repo="", worktree="", tags=None, kv=None):
    return {"id": hashlib.sha1(f"{source}:{key}".encode()).hexdigest()[:12],
            "source": source, "title": title or key, "summary": summary, "url": url,
            "date": date[:10], "repo": repo, "worktree": worktree,
            "tags": list(tags or []), "kv": dict(kv or {})}


def place_from_path(path):
    """('repo', 'worktree') for a path inside a checkout or one of its worktrees."""
    parts = pathlib.PurePosixPath(path).parts
    if ".worktrees" in parts:
        i = parts.index(".worktrees")
        return parts[i - 1], (parts[i + 1] if i + 1 < len(parts) else "")
    p = pathlib.Path(path)
    for d in [p, *p.parents]:
        if (d / ".git").exists():
            return d.name, ""
    return (p.name if p.suffix == "" else p.parent.name), ""


def place_from_slug(slug):
    """Undo the '/'-to-'-' slug of /understand by walking real directories."""
    cur, rest = pathlib.Path("/"), slug
    while rest:
        try:
            names = sorted((n.name for n in cur.iterdir() if n.is_dir()), key=len, reverse=True)
        except OSError:
            break
        for name in names:
            if rest == name or rest.startswith(name + "-"):
                cur, rest = cur / name, rest[len(name) + 1:]
                break
        else:
            break
    if rest or cur == pathlib.Path("/"):
        return slug, ""
    return place_from_path(cur)


def first_title(text):
    m = re.search(r"<title>(.*?)</title>", text, re.S | re.I)
    return html.unescape(m.group(1)).strip() if m else ""


def first_heading(md):
    m = re.search(r"^# (.+)$", md, re.M)
    return m.group(1).strip() if m else ""


def plain(text):
    """Markdown inline marks removed: links keep their text, code keeps its content."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"`{1,3}([^`]*)`{1,3}", r"\1", text)
    text = re.sub(r"(\*\*|__|\*|_)(\S.*?\S|\S)\1", r"\2", text)
    return re.sub(r"\s+", " ", text).strip()


def first_paragraph(md):
    for para in re.split(r"\n\s*\n", FRONT.sub("", md)):
        p = re.sub(r"^\s*(\d+[.)]|[-*])\s+", "", para.strip())
        if p and not p.startswith(("#", ">", "|", "```", "---")):
            return plain(p)[:240]
    return ""


def load_json(path):
    """The parsed file, or [] with a warning when it is missing or broken."""
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return []
    except (ValueError, OSError) as exc:
        print(f"hub: skipped {path}: {exc}", file=sys.stderr)
        return []


def understand(root):
    for run in load_json(root / "understand" / "catalog.json"):
        repo, wt = place_from_slug(run["repo_slug"])
        lens = run["lens"] + (f":{run['target']}" if run.get("target") else "")
        yield card("understand", f'{run["repo_slug"]}/{run["run_id"]}', f"{repo} · {lens}",
                   "/r/understand/" + run["report_rel_url"], summary=run.get("summary", ""),
                   date=run.get("timestamp", ""), repo=repo, worktree=wt,
                   kv={"lens": run["lens"], **({"commit": run["commit"]} if run.get("commit") else {})})


def docs(root):
    for d in load_json(root / "docs" / "index.json"):
        repo, wt = place_from_path(d["origin"]) if d.get("origin") else (d.get("repo", ""), "")
        yield card("doc", d["path"], d["title"], "/r/docs/" + d["path"], summary=d.get("summary", ""),
                   date=d.get("date", ""), repo=repo, worktree=wt, tags=d.get("tags"),
                   kv={"kind": d["kind"], **({"remote": d["repo"]} if d.get("repo") else {})})


def read(path):
    """The file's text, or None with a warning when it cannot be read."""
    try:
        return path.read_text(errors="replace")
    except OSError as exc:
        print(f"hub: skipped {path}: {exc}", file=sys.stderr)
        return None


def handoffs(root):
    for f in sorted((root / "handoffs").glob("*/*.md")):
        text = read(f)
        if text is None:
            continue
        m = FRONT.match(text)
        meta = dict(re.findall(r"^(\w+):\s*(.+)$", m.group(1), re.M)) if m else {}
        repo, wt = place_from_path(meta["directory"]) if meta.get("directory") else ("", "")
        yield card("handoff", str(f.relative_to(root)), first_heading(text) or f.stem,
                   "/r/" + f.relative_to(root).as_posix(), summary=first_paragraph(text),
                   date=meta.get("created", f.stem[:8]), repo=repo, worktree=wt)


def published(root):
    for f in sorted((root / "po").glob("*/index.html")):
        text = read(f)
        if text is None:
            continue
        yield card("published", f.parent.name, first_title(text) or f.parent.name,
                   f"/r/po/{f.parent.name}/", date=_mdate(f))


def teach(root):
    for f in sorted((root / "teach").glob("*/mission.md")):
        text = read(f)
        if text is None:
            continue
        lessons = len(list((f.parent / "lessons").glob("*.html")))
        yield card("teach", f.parent.name, first_heading(text) or f.parent.name, f"/r/teach/{f.parent.name}/",
                   summary=first_paragraph(text.split("\n", 1)[-1]), date=_mdate(f),
                   kv={"lessons": str(lessons)})


def _mdate(path):
    import datetime as dt
    return dt.date.fromtimestamp(path.stat().st_mtime).isoformat()


ADAPTERS = (understand, docs, handoffs, published, teach)


def collect(root):
    out = []
    for adapter in ADAPTERS:
        try:
            out.extend(adapter(pathlib.Path(root)))
        except FileNotFoundError:
            continue
        except (ValueError, KeyError, OSError, TypeError) as exc:
            print(f"hub: skipped source {adapter.__name__}: {exc}", file=sys.stderr)
    return out
