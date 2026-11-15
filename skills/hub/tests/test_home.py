"""The home page on synthetic cards: grouping, kind, freshness, details, aria, safety."""
import datetime as dt
import html
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB = pathlib.Path(__file__).resolve().parents[1] / "web"
BROWSER = shutil.which("chromium-headless-shell") or shutil.which("chromium")
EVIL = '<img src=x onerror="document.title=\'pwned\'">'
TODAY = dt.date.today()


def ago(days):
    return (TODAY - dt.timedelta(days=days)).isoformat()


def card(i, title="Alpha plan", date=None, repo="r1", source="doc", kv=None, tags=None, url=None, worktree="", summary=""):
    return {"id": f"c{i}", "title": title, "summary": summary, "date": ago(0) if date is None else date,
            "repo": repo, "worktree": worktree, "tags": tags or [], "kv": kv or {}, "source": source,
            "url": url or f"/r/docs/e{i}/index.html"}


class Handler(BaseHTTPRequestHandler):
    cards = []
    probe = ""

    def do_GET(self):
        if self.path == "/api/cards":
            body, kind = json.dumps({"cards": self.cards}).encode(), "application/json"
        elif self.path == "/api/vocabulary":
            body, kind = b'{"tags":{},"kv":{}}', "application/json"
        else:
            body, kind = (WEB / "index.html").read_bytes() + self.probe.encode(), "text/html"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@unittest.skipUnless(BROWSER, "needs a headless chromium")
class HomeTest(unittest.TestCase):
    def serve(self, cards, probe=""):
        handler = type("H", (Handler,), {"cards": cards, "probe": probe})
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        self.url = f"http://127.0.0.1:{httpd.server_address[1]}/index.html"

    def dom(self, cards, query="alpha", probe=""):
        self.serve(cards, probe)
        with tempfile.TemporaryDirectory() as profile:
            return subprocess.run([BROWSER, "--no-sandbox", "--disable-gpu", "--virtual-time-budget=4000",
                                   f"--user-data-dir={profile}", "--dump-dom", f"{self.url}#{query}"],
                                  capture_output=True, text=True, timeout=60).stdout

    def articles(self, dom):
        main = re.search(r"<main.*?</main>", dom, re.S).group(0)
        return re.findall(r"<article.*?</article>", main, re.S)

    def test_editions_of_one_document_group_under_the_newest(self):
        dom = self.dom([card(1, date=ago(20)), card(2, date=ago(1)), card(3, date=ago(9)),
                        card(4, repo="r2")])
        arts = self.articles(dom)
        self.assertEqual(len(arts), 2)
        grouped = next(a for a in arts if "3 editions" in a)
        self.assertIn('data-id="c2"', grouped)
        for n in (1, 2, 3):
            self.assertIn(f"/r/docs/e{n}/index.html", grouped)
        self.assertNotIn("1 edition", "".join(a for a in arts if "3 editions" not in a))
        self.assertIn("4 of 4 artefacts \u00b7 2 cards", dom)    # editions are artefacts; a group is one card

    def test_date_sits_at_the_top_right_of_its_card(self):
        # Layout, not markup: measure the date block (date + freshness) against its card in a real browser.
        probe = ("<script>var t=setInterval(function(){var a=document.querySelector('article.card');"
                 "var d=a&&a.querySelector('.when');if(!d||!d.querySelector('a'))return;clearInterval(t);"
                 "var r=a.getBoundingClientRect(),w=d.getBoundingClientRect();"
                 "document.body.setAttribute('data-pos',JSON.stringify({top:w.top-r.top,"
                 "right:r.right-w.right,left:w.left-r.left,width:r.width}))},50)</script>")
        dom = self.dom([card(1, title="Alpha plan", date=ago(3), kv={"kind": "report"}, summary="Short.")], probe=probe)
        raw = re.search(r'data-pos="([^"]*)"', dom)
        self.assertIsNotNone(raw, "probe did not run")
        pos = json.loads(html.unescape(raw.group(1)))
        self.assertLess(pos["top"], 40, pos)        # in the top band of the card
        self.assertLess(pos["right"], 40, pos)      # against the right edge
        self.assertGreater(pos["left"], pos["width"] / 2, pos)  # right half, not left

    def measure(self, cards, query, body):
        """Run `body` (a JS function body returning an object) once the page has loaded and drawn."""
        probe = ("<script>var t=setInterval(function(){if(!document.querySelector('#chips .chip'))return;"
                 "clearInterval(t);setTimeout(function(){document.body.setAttribute('data-pos',"
                 "JSON.stringify((function(){" + body + "})()))},50)},50)</script>")
        raw = re.search(r'data-pos="([^"]*)"', self.dom(cards, query=query, probe=probe))
        self.assertIsNotNone(raw, "probe did not run")
        return json.loads(html.unescape(raw.group(1)))

    HELP = ("var c=document.querySelector('#chips'),s=document.querySelector('.help summary'),"
            "d=document.querySelector('.help');")
    # The <details> block's own height is the space the help takes on the page; a closed one keeps only its pill.
    HELP_STATE = "return {chips:d.getBoundingClientRect().height,sum:s.getBoundingClientRect().height,open:d.open};"
    CARDS_ONE = [card(1, kv={"kind": "report"}, tags=["x"])]

    def test_help_folds_away_while_searching_but_stays_recoverable(self):
        pos = self.measure(self.CARDS_ONE, "alpha", self.HELP + self.HELP_STATE)
        self.assertLess(pos["chips"], 45, pos)     # just the pill: the hint and chips take no room
        self.assertFalse(pos["open"], pos)
        self.assertGreater(pos["sum"], 0, pos)     # a pill is left to bring them back

    def test_help_is_fully_shown_on_the_landing_state(self):
        pos = self.measure(self.CARDS_ONE, "", self.HELP + self.HELP_STATE)
        self.assertGreater(pos["chips"], 60, pos)
        self.assertTrue(pos["open"], pos)
        self.assertEqual(pos["sum"], 0, pos)       # no pill needed when everything is open

    def test_help_pill_reopens_the_chips(self):
        pos = self.measure(self.CARDS_ONE, "alpha",
                           self.HELP + "s.click();" + self.HELP_STATE)
        self.assertGreater(pos["chips"], 60, pos)
        self.assertTrue(pos["open"], pos)

    def test_escape_clears_the_search_and_unfolds_the_help(self):
        esc = ("var i=document.querySelector('#q');i.focus();"
               "i.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));")
        pos = self.measure(self.CARDS_ONE, "alpha",
                           self.HELP + esc + "var r={chips:d.getBoundingClientRect().height,sum:s.getBoundingClientRect().height,"
                           "open:d.open,q:document.querySelector('#q').value};return r;")
        self.assertEqual(pos["q"], "", pos)
        self.assertTrue(pos["open"], pos)
        self.assertGreater(pos["chips"], 60, pos)

    def test_title_match_is_case_insensitive_and_trimmed(self):
        dom = self.dom([card(1, title="Alpha plan"), card(2, title="  ALPHA PLAN ")])
        self.assertEqual(len(self.articles(dom)), 1)
        self.assertIn("2 editions", dom)

    def test_kind_badge_uses_kv_kind_then_source_never_generic_doc(self):
        dom = self.dom([card(1, title="Alpha one", kv={"kind": "report"}),
                        card(2, title="Alpha two", source="understand"),
                        card(3, title="Alpha three", source="")])
        a1, a2, a3 = (next(a for a in self.articles(dom) if f'data-id="c{i}"' in a) for i in (1, 2, 3))
        self.assertRegex(a1, r'class="src"[^>]*>report<')
        self.assertNotRegex(a1, r'class="src"[^>]*>doc<')
        self.assertRegex(a2, r'class="src"[^>]*>understand<')
        self.assertRegex(a3, r'class="src"[^>]*>doc<')

    def test_freshness_in_words_and_stale_marker(self):
        dom = self.dom([card(1, title="Alpha now"), card(2, title="Alpha mid", date=ago(3)),
                        card(3, title="Alpha old", date=ago(90)), card(4, title="Alpha none", date="")])
        by = {i: next(a for a in self.articles(dom) if f'data-id="c{i}"' in a) for i in (1, 2, 3, 4)}
        self.assertIn("today", by[1])
        self.assertNotIn("stale", by[1])
        self.assertIn("3 days ago", by[2])
        self.assertIn("3 months ago", by[3])
        self.assertIn("stale", by[3])
        self.assertIn(ago(90), by[3])
        self.assertNotRegex(by[4], r"ago|today|yesterday|stale")

    def test_repo_worktree_kv_fold_into_details_but_tags_do_not(self):
        dom = self.dom([card(1, repo="myrepo", worktree="mywt", kv={"lens": "deep"}, tags=["mytag"])])
        art = self.articles(dom)[0]
        det = re.search(r'<details class="meta".*?</details>', art, re.S).group(0)
        for text in ("myrepo", "mywt", "lens"):
            self.assertIn(text, det)
        self.assertNotIn("mytag", det)
        self.assertIn("mytag", art)
        self.assertEqual(art.count("<details"), 1)

    def test_aria_landmarks_and_noscript_in_served_html(self):
        dom = self.dom([card(1)])
        html = (WEB / "index.html").read_text()
        self.assertIn("role=\"search\"", html)
        self.assertRegex(html, r'<input id="q"[^>]*aria-label="[^"]+"')
        self.assertRegex(html, r'id="status"[^>]*aria-live="polite"|aria-live="polite"[^>]*id="status"')
        self.assertRegex(html, r"<noscript>(?:<p>)?idun needs JavaScript to list artefacts\.(?:</p>)?</noscript>")
        self.assertRegex(dom, r'<main[^>]*aria-label="[^"]+"')
        self.assertRegex(self.articles(dom)[0], r'<article[^>]*aria-labelledby="t-c1"')
        self.assertIn('id="t-c1"', dom)

    def test_hostile_text_stays_text_everywhere(self):
        dom = self.dom([card(1, title="Alpha " + EVIL, kv={"kind": EVIL}),
                        card(2, title="Alpha " + EVIL, kv={"kind": EVIL}, date=ago(5))])
        self.assertNotIn("<title>pwned</title>", dom)
        self.assertNotIn("<img src=", dom.split("<main")[1])
        self.assertIn("&lt;img src=x", dom)
        self.assertIn("2 editions", dom)

    def test_cross_origin_edition_url_is_not_linked(self):
        dom = self.dom([card(1), card(2, date=ago(4), url="//evil.example/x")])
        self.assertIn("2 editions", dom)
        self.assertNotIn("evil.example", dom)


if __name__ == "__main__":
    unittest.main()
