"""User edits to cards (tags and key-values), kept apart from the artefacts."""
import json
import os
import pathlib
import re
import tempfile
import threading

WORD = re.compile(r"^[\w.:/+-]{1,64}$")


class Overlay:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.lock = threading.Lock()
        try:
            self.data = json.loads(self.path.read_text())
        except (FileNotFoundError, ValueError):
            self.data = {}

    def edit(self, card_id, change):
        if set(change) - {"tags", "kv"}:
            raise ValueError("only tags and kv can be edited")
        if "tags" in change:
            tags = change["tags"]
            if not isinstance(tags, list) or not all(isinstance(t, str) and WORD.match(t) for t in tags):
                raise ValueError("tags must be a list of single words")
        if "kv" in change:
            kv = change["kv"]
            if not isinstance(kv, dict) or not all(
                    WORD.match(str(k)) and isinstance(v, str) and len(v) <= 200 for k, v in kv.items()):
                raise ValueError("kv must map single-word keys to strings")
        with self.lock:
            entry = self.data.setdefault(card_id, {})
            if "tags" in change:
                entry["tags"] = list(dict.fromkeys(change["tags"]))
            if "kv" in change:
                entry.setdefault("kv", {}).update(change["kv"])
            self._save()
            return entry

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".overlay-")
        with os.fdopen(fd, "w") as f:
            json.dump(self.data, f, indent=1)
        os.replace(tmp, self.path)

    def apply(self, cards):
        for c in cards:
            e = self.data.get(c["id"])
            if not e:
                continue
            if "tags" in e:
                c["tags"] = list(e["tags"])
            kv = {**c["kv"], **e.get("kv", {})}
            c["kv"] = {k: v for k, v in kv.items() if v != ""}
        return cards


def vocabulary(cards):
    tags, kv = {}, {}
    for c in cards:
        for t in c.get("tags", []):
            tags[t] = tags.get(t, 0) + 1
        for k, v in c.get("kv", {}).items():
            kv.setdefault(k, {})
            kv[k][v] = kv[k].get(v, 0) + 1
    return {"tags": tags, "kv": kv}
