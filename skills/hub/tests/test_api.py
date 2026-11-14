"""The hub HTTP API, tested against a real server on a free loopback port."""
import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from hub import server  # noqa: E402


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.root = base / "agent-skills"
        (self.root / "po" / "plan").mkdir(parents=True)
        (self.root / "po" / "plan" / "index.html").write_text("<title>PI plan</title>")
        self.httpd = server.make_server("127.0.0.1", 0, self.root, base / "state" / "overlay.json")
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def call(self, method, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_cards_lists_every_artefact(self):
        status, body = self.call("GET", "/api/cards")
        self.assertEqual(status, 200)
        self.assertEqual([c["title"] for c in body["cards"]], ["PI plan"])

    def test_edit_tags_then_see_them_in_cards_and_vocabulary(self):
        cid = self.call("GET", "/api/cards")[1]["cards"][0]["id"]
        status, _ = self.call("PATCH", f"/api/cards/{cid}", {"tags": ["takos"], "kv": {"pi": "3-26"}})
        self.assertEqual(status, 200)
        card = self.call("GET", "/api/cards")[1]["cards"][0]
        self.assertEqual((card["tags"], card["kv"]["pi"]), (["takos"], "3-26"))
        vocab = self.call("GET", "/api/vocabulary")[1]
        self.assertEqual(vocab["tags"], {"takos": 1})

    def test_unknown_card_is_404_and_bad_edit_is_400(self):
        self.assertEqual(self.call("PATCH", "/api/cards/nope", {"tags": []})[0], 404)
        cid = self.call("GET", "/api/cards")[1]["cards"][0]["id"]
        self.assertEqual(self.call("PATCH", f"/api/cards/{cid}", {"tags": "x"})[0], 400)

    def test_cross_site_writes_are_refused(self):
        cid = self.call("GET", "/api/cards")[1]["cards"][0]["id"]
        status, _ = self.call("PATCH", f"/api/cards/{cid}", {"tags": ["a"]},
                              headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
