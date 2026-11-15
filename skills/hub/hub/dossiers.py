"""Dossiers: user-made collections of artefact cards, kept apart from the artefacts.

A dossier has a title, plain-text notes, its own tags and a list of member card ids. Members
live on the dossier, so one document can sit in many dossiers and the document is never touched.
The dossier card shows the consolidated tags: its own first, then those of its members.
"""
import datetime
import json
import os
import pathlib
import tempfile
import threading
import uuid

from .store import WORD

MAX_TITLE, MAX_NOTES, MAX_MEMBERS, MAX_MEMBER_NOTE = 120, 2000, 500, 300
CREATE_KEYS = {"title", "notes", "tags", "members"}
EDIT_KEYS = {"title", "notes", "tags", "add", "remove", "order", "member_notes"}


def _ids(value, field, known=None):
    if not isinstance(value, list) or not all(isinstance(i, str) for i in value):
        raise ValueError(f"{field} must be a list of card ids")
    if known is not None and any(i not in known for i in value):
        raise ValueError(f"{field} has an unknown card id")
    return list(dict.fromkeys(value))


def _clean(change, allowed, known):
    if not isinstance(change, dict) or set(change) - allowed:
        raise ValueError("only " + ", ".join(sorted(allowed)) + " can be set")
    out = {}
    if "title" in change:
        title = change["title"]
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > MAX_TITLE:
            raise ValueError(f"title must be 1 to {MAX_TITLE} characters")
        out["title"] = title.strip()
    if "notes" in change:
        notes = change["notes"]
        if not isinstance(notes, str) or len(notes) > MAX_NOTES:
            raise ValueError(f"notes must be text of at most {MAX_NOTES} characters")
        out["notes"] = notes
    if "tags" in change:
        tags = change["tags"]
        if not isinstance(tags, list) or not all(isinstance(t, str) and WORD.match(t) for t in tags):
            raise ValueError("tags must be a list of single words")
        out["tags"] = list(dict.fromkeys(tags))
    for key in ("members", "add"):
        if key in change:
            out[key] = _ids(change[key], key, known)
    for key in ("remove", "order"):
        if key in change:
            out[key] = _ids(change[key], key)
    if "member_notes" in change:
        notes = change["member_notes"]
        if not isinstance(notes, dict) or not all(
                isinstance(k, str) and isinstance(v, str) and len(v) <= MAX_MEMBER_NOTE for k, v in notes.items()):
            raise ValueError(f"member_notes must map card ids to text of at most {MAX_MEMBER_NOTE} characters")
        out["member_notes"] = notes
    return out


class Dossiers:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.lock = threading.Lock()
        try:
            self.data = json.loads(self.path.read_text())
        except (FileNotFoundError, ValueError):
            self.data = {}

    def create(self, change, known):
        c = _clean(change, CREATE_KEYS, known)
        if "title" not in c:
            raise ValueError("title is required")
        if not c.get("members"):
            raise ValueError("members must hold at least one card")
        if len(c["members"]) > MAX_MEMBERS:
            raise ValueError(f"a dossier holds at most {MAX_MEMBERS} cards")
        today = datetime.date.today().isoformat()
        record = {"id": uuid.uuid4().hex[:12], "title": c["title"], "notes": c.get("notes", ""),
                  "tags": c.get("tags", []), "members": c["members"], "created": today, "updated": today}
        with self.lock:
            self.data[record["id"]] = record
            self._save()
        return record

    def edit(self, did, change, known):
        c = _clean(change, EDIT_KEYS, known)
        with self.lock:
            record = self.data.get(did)
            if record is None:
                raise KeyError(did)
            members = [m for m in record["members"] if m not in c.get("remove", [])]
            members += [m for m in c.get("add", []) if m not in members]
            if len(members) > MAX_MEMBERS:
                raise ValueError(f"a dossier holds at most {MAX_MEMBERS} cards")
            if "order" in c:
                if len(c["order"]) != len(members) or set(c["order"]) != set(members):
                    raise ValueError("order must list exactly the dossier's documents, each once")
                members = c["order"]
            notes = {m: n for m, n in record.get("member_notes", {}).items() if m in members}
            for m, text in c.get("member_notes", {}).items():
                if m not in members:
                    raise ValueError("member_notes has an id that is not in this dossier")
                if text.strip():
                    notes[m] = text.strip()
                else:
                    notes.pop(m, None)
            for key in ("title", "notes", "tags"):
                if key in c:
                    record[key] = c[key]
            record["members"], record["member_notes"] = members, notes
            record["updated"] = datetime.date.today().isoformat()
            self._save()
            return dict(record)

    def delete(self, did):
        with self.lock:
            if did not in self.data:
                raise KeyError(did)
            del self.data[did]
            self._save()

    def own_tags(self):
        return [list(d["tags"]) for d in self.data.values()]

    def card(self, record, by_id):
        present = [m for m in record["members"] if m in by_id]
        inherited = [t for m in present for t in by_id[m].get("tags", [])]
        return {"id": record["id"], "title": record["title"], "summary": record["notes"], "notes": record["notes"],
                "date": record["updated"], "repo": "", "worktree": "", "kv": {}, "source": "dossier", "url": "",
                "own_tags": list(record["tags"]), "tags": list(dict.fromkeys(record["tags"] + inherited)),
                "members": present, "missing": len(record["members"]) - len(present),
                "member_notes": {m: n for m, n in record.get("member_notes", {}).items() if m in present}}

    def memberships(self):
        """card id -> [{id, title}] of the dossiers that hold it."""
        out = {}
        for r in self.data.values():
            for m in r["members"]:
                out.setdefault(m, []).append({"id": r["id"], "title": r["title"]})
        return out

    def cards(self, artefacts):
        by_id = {c["id"]: c for c in artefacts}
        return [self.card(r, by_id) for r in self.data.values()]

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".dossiers-")
        with os.fdopen(fd, "w") as f:
            json.dump(self.data, f, indent=1)
        os.replace(tmp, self.path)
