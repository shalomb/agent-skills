"""The landing page in a real headless browser: hostile card text must stay text."""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from hub import server  # noqa: E402

WEB = pathlib.Path(__file__).resolve().parents[1] / "web"
BROWSER = shutil.which("chromium-headless-shell") or shutil.which("chromium")
EVIL = '<img src=x onerror="document.title=\'pwned\'">'


@unittest.skipUnless(BROWSER, "needs a headless chromium")
class PageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        root = base / "agent-skills"
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "index.json").write_text(json.dumps([{
            "title": "Safe " + EVIL, "kind": "brief", "date": "2026-11-14",
            "summary": EVIL, "tags": [EVIL[:20]], "repo": "", "path": "b/index.html"},
            {"title": "Elsewhere", "kind": "brief", "date": "2026-11-14", "summary": "", "tags": [],
             "repo": "", "path": "//evil.example/x"}]))
        api = server.make_server("127.0.0.1", 0, root, base / "overlay.json")
        api.RequestHandlerClass.__name__  # noqa: B018
        hub = api.RequestHandlerClass

        class Both(SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=str(WEB), **k)

            def do_GET(self):
                if self.path.startswith("/api/"):
                    return hub.do_GET(self)
                return super().do_GET()

            send = hub.send

            def log_message(self, *a):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Both)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/index.html"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def dom(self, query):
        return subprocess.run([BROWSER, "--no-sandbox", "--disable-gpu", "--virtual-time-budget=4000",
                               "--dump-dom", f"{self.url}#{query}"],
                              capture_output=True, text=True, timeout=60).stdout

    def test_hostile_titles_summaries_and_tags_render_as_text(self):
        dom = self.dom("safe")
        self.assertIn("1 of 2 artefacts", dom)
        self.assertNotIn("<title>pwned</title>", dom)
        self.assertNotIn("<img src=", dom.split("<main")[1])
        self.assertIn("&lt;img src=x", dom)

    def test_cards_only_link_within_this_site(self):
        dom = self.dom("elsewhere")
        self.assertIn("1 of 2 artefacts", dom)
        self.assertNotIn("evil.example", dom)


if __name__ == "__main__":
    unittest.main()
