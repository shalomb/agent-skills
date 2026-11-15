"""Hub API: cards, vocabulary and edits. Static files stay with nginx.

GET   /api/cards          {"cards": [...]}   rebuilt from disk, cached 5 s
GET   /api/vocabulary     {"tags": {t: n}, "kv": {k: {v: n}}}
PATCH /api/cards/<id>     {"tags": [...], "kv": {k: v}}   ("" removes a key)
POST  /api/dossiers       {"title", "members": [card ids], "notes"?, "tags"?}   201 + the dossier card
PATCH /api/dossiers/<id>  {"title"?, "notes"?, "tags"?, "add"?: [ids], "remove"?: [ids]}
DELETE /api/dossiers/<id> removes the dossier, never its documents

Binds to loopback only; nginx proxies /api/ to it. Writes refuse a foreign
Origin, so a page on another site cannot change tags.
"""
import argparse
import json
import os
import pathlib
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from . import cards as cards_mod
from . import dossiers, store

CACHE_SECONDS = 5
CARD_PATH = re.compile(r"^/api/cards/([0-9a-f]{6,40})$")
DOSSIER_PATH = re.compile(r"^/api/dossiers/([0-9a-f]{6,40})$")


class Hub:
    def __init__(self, root, overlay_path):
        self.root = pathlib.Path(root)
        self.overlay = store.Overlay(overlay_path)
        self.dossiers = dossiers.Dossiers(pathlib.Path(overlay_path).parent / "dossiers.json")
        self._cache, self._at = None, 0.0

    def artefacts(self, fresh=False):
        if fresh or self._cache is None or time.monotonic() - self._at > CACHE_SECONDS:
            self._cache, self._at = cards_mod.collect(self.root), time.monotonic()
        return self.overlay.apply([dict(c, tags=list(c["tags"]), kv=dict(c["kv"])) for c in self._cache])

    def cards(self, fresh=False):
        found = self.artefacts(fresh)
        held = self.dossiers.memberships()
        return [dict(c, in_dossiers=held.get(c["id"], [])) for c in found] + self.dossiers.cards(found)

    def vocabulary(self):
        """Tags are counted where they are written: a dossier adds only its own, never its members' again."""
        return store.vocabulary(self.artefacts() + [{"tags": t, "kv": {}} for t in self.dossiers.own_tags()])


def make_handler(hub):
    class Handler(BaseHTTPRequestHandler):
        server_version = "hub"

        def log_message(self, fmt, *args):
            pass

        def send(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/api/cards":
                return self.send(200, {"cards": hub.cards()})
            if path == "/api/vocabulary":
                return self.send(200, hub.vocabulary())
            return self.send(404, {"error": "not found"})

        def body(self):
            """The JSON body of a write, or None after sending the error. Foreign origins are refused."""
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).netloc != self.headers.get("Host"):
                self.send(403, {"error": "foreign origin"})
                return None
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length > 65536:
                    raise ValueError("body too large")
                return json.loads(self.rfile.read(length) or b"{}")
            except ValueError as exc:
                self.send(400, {"error": str(exc)})
                return None

        def dossier_card(self, did):
            return next(c for c in hub.cards() if c["id"] == did)

        def do_POST(self):
            if urlparse(self.path).path != "/api/dossiers":
                return self.send(404, {"error": "not found"})
            change = self.body()
            if change is None:
                return
            try:
                record = hub.dossiers.create(change, {c["id"] for c in hub.artefacts()})
            except ValueError as exc:
                return self.send(400, {"error": str(exc)})
            return self.send(201, self.dossier_card(record["id"]))

        def do_DELETE(self):
            m = DOSSIER_PATH.match(urlparse(self.path).path)
            if not m:
                return self.send(404, {"error": "not found"})
            if self.body() is None:
                return
            try:
                hub.dossiers.delete(m.group(1))
            except KeyError:
                return self.send(404, {"error": "no such dossier"})
            return self.send(200, {"deleted": m.group(1)})

        def do_PATCH(self):
            path = urlparse(self.path).path
            change = self.body()
            if change is None:
                return
            d = DOSSIER_PATH.match(path)
            if d:
                try:
                    hub.dossiers.edit(d.group(1), change, {c["id"] for c in hub.artefacts()})
                except KeyError:
                    return self.send(404, {"error": "no such dossier"})
                except ValueError as exc:
                    return self.send(400, {"error": str(exc)})
                return self.send(200, self.dossier_card(d.group(1)))
            m = CARD_PATH.match(path)
            if not m:
                return self.send(404, {"error": "not found"})
            if m.group(1) in hub.dossiers.data:
                return self.send(400, {"error": "edit a dossier at /api/dossiers/<id>"})
            if m.group(1) not in {c["id"] for c in hub.artefacts()}:
                return self.send(404, {"error": "no such card"})
            try:
                hub.overlay.edit(m.group(1), change)
            except ValueError as exc:
                return self.send(400, {"error": str(exc)})
            card = next(c for c in hub.artefacts() if c["id"] == m.group(1))
            return self.send(200, card)

    return Handler


def make_server(host, port, root, overlay_path):
    return ThreadingHTTPServer((host, port), make_handler(Hub(root, overlay_path)))


def default_root():
    return pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache") / "agent-skills"


def default_overlay():
    state = pathlib.Path(os.environ.get("XDG_STATE_HOME") or pathlib.Path.home() / ".local" / "state")
    return state / "agent-skills" / "hub" / "overlay.json"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--root", type=pathlib.Path, default=default_root())
    ap.add_argument("--overlay", type=pathlib.Path, default=default_overlay())
    a = ap.parse_args()
    httpd = make_server("127.0.0.1", a.port, a.root, a.overlay)
    print(f"hub api on 127.0.0.1:{a.port}, root {a.root}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
